
from flask import (
    Flask, render_template, request,
    redirect, url_for, flash, jsonify
)
from database import get_connection, create_database
from datetime import datetime, date
import json

app = Flask(__name__)
app.secret_key = "medicine_reminder_v3_secret"


def get_today():
    return date.today().isoformat()


def get_doses(search=""):
    conn = get_connection()
    today = get_today()
    now = datetime.now()

    query = """
        SELECT * FROM medicines
        WHERE start_date <= ?
        AND (end_date IS NULL OR end_date = '' OR end_date >= ?)
    """
    params = [today, today]

    if search:
        query += " AND name LIKE ?"
        params.append(f"%{search}%")

    query += " ORDER BY name"

    medicines = conn.execute(query, params).fetchall()
    doses = []

    for medicine in medicines:
        times = json.loads(medicine["schedule_times"])

        for scheduled_time in times:
            log = conn.execute("""
                SELECT status FROM dose_logs
                WHERE medicine_id = ?
                AND dose_date = ?
                AND scheduled_time = ?
            """, (
                medicine["id"], today, scheduled_time
            )).fetchone()

            status = log["status"] if log else "Pending"

            scheduled = datetime.strptime(
                today + " " + scheduled_time, "%Y-%m-%d %H:%M"
            )

            if not log and now > scheduled.replace(minute=scheduled.minute) :
                if (now - scheduled).total_seconds() > 3600:
                    status = "Missed"

            doses.append({
                "id": medicine["id"],
                "name": medicine["name"],
                "dosage": medicine["dosage"],
                "instructions": medicine["instructions"],
                "time": scheduled_time,
                "status": status
            })

    conn.close()
    return sorted(doses, key=lambda x: x["time"])


@app.route("/")
def index():
    search = request.args.get("search", "").strip()
    doses = get_doses(search)

    total = len(doses)
    taken = sum(d["status"] == "Taken" for d in doses)
    missed = sum(d["status"] == "Missed" for d in doses)
    pending = sum(d["status"] == "Pending" for d in doses)

    progress = round((taken / total) * 100) if total else 0

    return render_template(
        "index.html",
        doses=doses,
        total=total,
        taken=taken,
        missed=missed,
        pending=pending,
        progress=progress,
        search=search
    )


@app.route("/add", methods=["GET", "POST"])
def add_medicine():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        dosage = request.form.get("dosage", "").strip()
        instructions = request.form.get("instructions", "").strip()
        times = request.form.getlist("times")
        start_date = request.form.get("start_date")
        end_date = request.form.get("end_date") or None

        if not name or not dosage or not start_date or not times:
            flash("Please fill all required fields.")
            return redirect(url_for("add_medicine"))

        if len(set(times)) != len(times):
            flash("Duplicate reminder times are not allowed.")
            return redirect(url_for("add_medicine"))

        try:
            for t in times:
                datetime.strptime(t, "%H:%M")

            datetime.strptime(start_date, "%Y-%m-%d")

            if end_date:
                datetime.strptime(end_date, "%Y-%m-%d")
                if end_date < start_date:
                    raise ValueError("End date cannot be before start date.")

            times.sort()

            conn = get_connection()
            conn.execute("""
                INSERT INTO medicines
                (name, dosage, instructions, schedule_times,
                 start_date, end_date)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                name, dosage, instructions,
                json.dumps(times), start_date, end_date
            ))
            conn.commit()
            conn.close()

            flash("Medicine added successfully!")
            return redirect(url_for("index"))

        except ValueError:
            flash("Invalid time or date. Please check your entries.")

    return render_template("add_medicine.html")


@app.route("/edit/<int:medicine_id>", methods=["GET", "POST"])
def edit_medicine(medicine_id):
    conn = get_connection()

    medicine = conn.execute(
        "SELECT * FROM medicines WHERE id = ?",
        (medicine_id,)
    ).fetchone()

    if not medicine:
        conn.close()
        flash("Medicine not found.")
        return redirect(url_for("index"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        dosage = request.form.get("dosage", "").strip()
        instructions = request.form.get("instructions", "").strip()
        times = request.form.getlist("times")
        start_date = request.form.get("start_date")
        end_date = request.form.get("end_date") or None

        try:
            if not name or not dosage or not start_date or not times:
                raise ValueError()

            if len(set(times)) != len(times):
                raise ValueError()

            for t in times:
                datetime.strptime(t, "%H:%M")

            datetime.strptime(start_date, "%Y-%m-%d")

            if end_date:
                datetime.strptime(end_date, "%Y-%m-%d")
                if end_date < start_date:
                    raise ValueError()

            conn.execute("""
                UPDATE medicines
                SET name = ?, dosage = ?, instructions = ?,
                    schedule_times = ?, start_date = ?, end_date = ?
                WHERE id = ?
            """, (
                name, dosage, instructions, json.dumps(sorted(times)),
                start_date, end_date, medicine_id
            ))
            conn.commit()
            conn.close()

            flash("Medicine updated successfully!")
            return redirect(url_for("index"))

        except ValueError:
            flash("Please check the entered details.")
            conn.close()
            return redirect(url_for("edit_medicine", medicine_id=medicine_id))

    conn.close()
    return render_template(
        "edit_medicine.html",
        medicine=medicine,
        times=json.loads(medicine["schedule_times"])
    )


@app.route("/delete/<int:medicine_id>", methods=["POST"])
def delete_medicine(medicine_id):
    conn = get_connection()
    conn.execute("DELETE FROM medicines WHERE id = ?", (medicine_id,))
    conn.commit()
    conn.close()

    flash("Medicine deleted successfully!")
    return redirect(url_for("index"))


@app.route("/update_status", methods=["POST"])
def update_status():
    data = request.get_json(silent=True) or {}

    try:
        medicine_id = int(data.get("id"))
        scheduled_time = data.get("time")
        status = data.get("status")

        datetime.strptime(scheduled_time, "%H:%M")

        if status not in ["Taken", "Missed"]:
            return jsonify({"success": False, "message": "Invalid status"}), 400

        conn = get_connection()

        medicine = conn.execute(
            "SELECT id FROM medicines WHERE id = ?",
            (medicine_id,)
        ).fetchone()

        if not medicine:
            conn.close()
            return jsonify({"success": False, "message": "Medicine not found"}), 404

        today = get_today()

        conn.execute("""
            INSERT INTO dose_logs
            (medicine_id, dose_date, scheduled_time, status, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(medicine_id, dose_date, scheduled_time)
            DO UPDATE SET status = excluded.status,
                          updated_at = excluded.updated_at
        """, (
            medicine_id, today, scheduled_time, status,
            datetime.now().isoformat(timespec="seconds")
        ))

        conn.commit()
        conn.close()

        return jsonify({"success": True})

    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "Invalid request"}), 400


@app.route("/history")
def history():
    conn = get_connection()

    records = conn.execute("""
        SELECT dose_logs.*, medicines.name, medicines.dosage
        FROM dose_logs
        JOIN medicines ON medicines.id = dose_logs.medicine_id
        ORDER BY dose_date DESC, scheduled_time DESC
    """).fetchall()

    conn.close()
    return render_template("history.html", records=records)


@app.route("/api/due")
def due_reminders():
    now = datetime.now()
    today = get_today()
    doses = get_doses()

    due = []

    for dose in doses:
        if dose["status"] != "Pending":
            continue

        scheduled = datetime.strptime(
            today + " " + dose["time"], "%Y-%m-%d %H:%M"
        )

        if 0 <= (now - scheduled).total_seconds() <= 3600:
            due.append(dose)

    return jsonify(due)


if __name__ == "__main__":
    create_database()
    app.run(debug=True)
