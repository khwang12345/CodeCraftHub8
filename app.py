from flask import Flask, request, jsonify
import json
import os
from datetime import datetime

# CodeCraftHub - Simple Flask REST API using a JSON file as storage
# Requirements implemented:
# - CRUD endpoints for courses under /api/courses
# - Data stored in a JSON file named "courses.json" (auto-created if missing)
# - Each course has: id (auto-increment starting from 1), name, description,
#   target_date (YYYY-MM-DD), status (Not Started, In Progress, Completed),
#   created_at (timestamp)
# - Basic error handling for missing fields, not found, invalid status, and IO errors
# - Supports both:
#     PUT /api/courses/<id>
#     PUT /api/courses with {"id": 1, ...}

app = Flask(__name__)

# Path to the JSON file
DATA_FILE = os.path.join(os.path.dirname(__file__), "courses.json")

# Allowed statuses
ALLOWED_STATUSES = {"Not Started", "In Progress", "Completed"}


def ensure_data_file():
    """
    Ensure the courses.json file exists.
    If it doesn't exist, create it with an empty list.
    """
    if not os.path.exists(DATA_FILE):
        try:
            os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
        except Exception:
            pass

        try:
            with open(DATA_FILE, "w", encoding="utf-8") as f:
                json.dump([], f, indent=2)
        except Exception as e:
            raise RuntimeError(f"Failed to create data file: {e}")


def load_data():
    """
    Load the list of courses from the JSON file.
    Returns a list of course dictionaries.
    """
    ensure_data_file()

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)

            if isinstance(data, list):
                return data

            return []

    except json.JSONDecodeError:
        return []
    except FileNotFoundError:
        return []
    except Exception as e:
        print(f"Error reading data file: {e}")
        return []


def save_data(data):
    """
    Save the provided list of courses back to the JSON file.
    """
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"Error writing data file: {e}")
        raise


def get_next_id(courses):
    """
    Compute the next auto-incremented ID.
    """
    max_id = max((course.get("id", 0) for course in courses), default=0)
    return max_id + 1


def is_valid_date(date_str):
    """
    Validate date string is in YYYY-MM-DD format.
    """
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except (ValueError, TypeError):
        return False


def validate_payload_for_create(payload):
    """
    Validate payload for creating a course.
    All fields are required.
    """
    errors = []

    if not isinstance(payload, dict):
        errors.append("Payload must be a JSON object.")
        return errors

    name = payload.get("name")
    description = payload.get("description")
    target_date = payload.get("target_date")
    status = payload.get("status")

    if not isinstance(name, str) or not name.strip():
        errors.append("Field 'name' is required and must be a non-empty string.")

    if not isinstance(description, str) or not description.strip():
        errors.append("Field 'description' is required and must be a non-empty string.")

    if not isinstance(target_date, str) or not is_valid_date(target_date):
        errors.append("Field 'target_date' is required and must be a valid date in YYYY-MM-DD.")

    if status not in ALLOWED_STATUSES:
        errors.append(f"Field 'status' must be one of {sorted(ALLOWED_STATUSES)}.")

    return errors


def validate_payload_for_update(payload, require_id=False):
    """
    Validate payload for updating a course.

    If require_id=True:
        Used for PUT /api/courses, where the id must be inside the JSON body.

    If require_id=False:
        Used for PUT /api/courses/<id>, where the id comes from the URL.

    Fields are optional, but if provided, they must be valid.
    """
    errors = []

    if not isinstance(payload, dict):
        errors.append("Payload must be a JSON object.")
        return errors

    if require_id and "id" not in payload:
        errors.append("Field 'id' is required for updating a course.")

    if "name" in payload:
        if not isinstance(payload["name"], str) or not payload["name"].strip():
            errors.append("Field 'name' if provided must be a non-empty string.")

    if "description" in payload:
        if not isinstance(payload["description"], str) or not payload["description"].strip():
            errors.append("Field 'description' if provided must be a non-empty string.")

    if "target_date" in payload:
        if not isinstance(payload["target_date"], str) or not is_valid_date(payload["target_date"]):
            errors.append("Field 'target_date' if provided must be a valid date in YYYY-MM-DD.")

    if "status" in payload:
        if payload["status"] not in ALLOWED_STATUSES:
            errors.append(f"Field 'status' if provided must be one of {sorted(ALLOWED_STATUSES)}.")

    return errors


def apply_course_updates(course, payload):
    """
    Apply partial updates to a course.
    Only fields included in the payload are changed.
    """
    if "name" in payload:
        course["name"] = payload["name"].strip()

    if "description" in payload:
        course["description"] = payload["description"].strip()

    if "target_date" in payload:
        course["target_date"] = payload["target_date"]

    if "status" in payload:
        course["status"] = payload["status"]

    return course


# 1) Create a new course
@app.route("/api/courses", methods=["POST"])
def create_course():
    payload = request.get_json(silent=True)

    if payload is None:
        return jsonify({"error": "Request payload must be JSON."}), 400

    errors = validate_payload_for_create(payload)

    if errors:
        return jsonify({"errors": errors}), 400

    try:
        courses = load_data()
        new_id = get_next_id(courses)

        new_course = {
            "id": new_id,
            "name": payload["name"].strip(),
            "description": payload["description"].strip(),
            "target_date": payload["target_date"],
            "status": payload["status"],
            "created_at": datetime.utcnow().isoformat() + "Z",
        }

        courses.append(new_course)
        save_data(courses)

        return jsonify(new_course), 201

    except Exception as e:
        print(f"Error creating course: {e}")
        return jsonify({"error": "Internal server error while creating the course."}), 500


# 2) Get all courses
@app.route("/api/courses", methods=["GET"])
def get_all_courses():
    try:
        courses = load_data()
        return jsonify(courses), 200

    except Exception as e:
        print(f"Error loading courses: {e}")
        return jsonify({"error": "Internal server error while loading courses."}), 500


# 3) Get a specific course
@app.route("/api/courses/<int:course_id>", methods=["GET"])
def get_course(course_id):
    try:
        courses = load_data()
        course = next((c for c in courses if c.get("id") == course_id), None)

        if course is None:
            return jsonify({"error": "Course not found."}), 404

        return jsonify(course), 200

    except Exception as e:
        print(f"Error retrieving course: {e}")
        return jsonify({"error": "Internal server error while retrieving the course."}), 500


# 4) Update a course using REST-style URL:
#    PUT /api/courses/1
@app.route("/api/courses/<int:course_id>", methods=["PUT"])
def update_course_by_id(course_id):
    payload = request.get_json(silent=True)

    if payload is None:
        return jsonify({"error": "Request payload must be JSON."}), 400

    errors = validate_payload_for_update(payload, require_id=False)

    if errors:
        return jsonify({"errors": errors}), 400

    try:
        courses = load_data()
        course = next((c for c in courses if c.get("id") == course_id), None)

        if course is None:
            return jsonify({"error": "Course not found."}), 404

        updated_course = apply_course_updates(course, payload)

        save_data(courses)

        return jsonify(updated_course), 200

    except Exception as e:
        print(f"Error updating course: {e}")
        return jsonify({"error": "Internal server error while updating the course."}), 500


# 5) Update a course using body ID:
#    PUT /api/courses
#    Body example: {"id": 1, "status": "In Progress"}
@app.route("/api/courses", methods=["PUT"])
def update_course():
    payload = request.get_json(silent=True)

    if payload is None:
        return jsonify({"error": "Request payload must be JSON."}), 400

    errors = validate_payload_for_update(payload, require_id=True)

    if errors:
        return jsonify({"errors": errors}), 400

    try:
        courses = load_data()
        course_id = payload["id"]

        course = next((c for c in courses if c.get("id") == course_id), None)

        if course is None:
            return jsonify({"error": "Course not found."}), 404

        updated_course = apply_course_updates(course, payload)

        save_data(courses)

        return jsonify(updated_course), 200

    except Exception as e:
        print(f"Error updating course: {e}")
        return jsonify({"error": "Internal server error while updating the course."}), 500


# 6) Delete a course using body ID:
#    DELETE /api/courses
#    Body example: {"id": 1}
@app.route("/api/courses", methods=["DELETE"])
def delete_course():
    payload = request.get_json(silent=True)

    if payload is None or "id" not in payload:
        return jsonify({"error": "Request payload must include 'id' to delete a course."}), 400

    course_id = payload["id"]

    try:
        courses = load_data()
        course = next((c for c in courses if c.get("id") == course_id), None)

        if course is None:
            return jsonify({"error": "Course not found."}), 404

        courses = [c for c in courses if c.get("id") != course_id]
        save_data(courses)

        return jsonify({"message": "Course deleted."}), 200

    except Exception as e:
        print(f"Error deleting course: {e}")
        return jsonify({"error": "Internal server error while deleting the course."}), 500


# 7) Delete a course using REST-style URL:
#    DELETE /api/courses/1
@app.route("/api/courses/<int:course_id>", methods=["DELETE"])
def delete_course_by_id(course_id):
    try:
        courses = load_data()
        course = next((c for c in courses if c.get("id") == course_id), None)

        if course is None:
            return jsonify({"error": "Course not found."}), 404

        courses = [c for c in courses if c.get("id") != course_id]
        save_data(courses)

        return jsonify({"message": "Course deleted."}), 200

    except Exception as e:
        print(f"Error deleting course: {e}")
        return jsonify({"error": "Internal server error while deleting the course."}), 500


if __name__ == "__main__":
    try:
        ensure_data_file()
    except Exception as e:
        print(f"Failed to prepare data file: {e}")
        raise

    app.run(debug=True)