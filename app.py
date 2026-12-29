
from flask import (
    Flask, render_template, request,
    redirect, url_for, flash, jsonify
)
from database import create_database, get_connection
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = "medicine_reminder_v2_secret"

create_database()


def current_time():
    return datetime.now().strftime("%Y-%m-%dT%H:%M")


@app.route("/")
def home():
    conn = get_connection()

    medicines = conn.execute("""
        SELECT * FROM medicines
        WHERE status = 'Pending'
        ORDER BY COALESCE(snoozed_until, scheduled_at)
    """).fetchall()

    total = conn.execute(
        "SELECT COUNT(*) FROM medicines"
    ).fetchone()[0]

    completed = conn.execute("""
        SELECT COUNT(*) FROM medicines
        WHERE status = 'Completed'
    """).fetchone()[0]

    pending = conn.execute("""
        SELECT COUNT(*) FROM medicines
        WHERE status = 'Pending'
    """).fetchone()[0]

    percentage = round(
        (completed / total) * 100, 1
    ) if total else 0

    conn.close()

    return render_template(
        "index.html",
        medicines=medicines,
        total=total,
        completed=completed,
        pending=pending,
        percentage=percentage
    )


@app.route("/add", methods=["GET", "POST"])
def add_medicine():

    if request.method == "POST":
        name = request.form["medicine_name"].strip()
        dosage = request.form["dosage"].strip()
        scheduled_at = request.form["scheduled_at"]

        if not name or not dosage or not scheduled_at:
            flash("Please fill all fields.")
            return redirect(url_for("add_medicine"))

        conn = get_connection()

        conn.execute("""
            INSERT INTO medicines
            (medicine_name, dosage, scheduled_at)
            VALUES (?, ?, ?)
        """, (name, dosage, scheduled_at))

        conn.commit()
        conn.close()

        flash("Medicine added successfully!")
        return redirect(url_for("home"))

    return render_template("add_medicine.html")


@app.route("/complete/<int:medicine_id>", methods=["POST"])
def complete_medicine(medicine_id):

    conn = get_connection()

    conn.execute("""
        UPDATE medicines
        SET status = 'Completed',
            taken_at = ?,
            snoozed_until = NULL
        WHERE id = ? AND status = 'Pending'
    """, (current_time(), medicine_id))

    conn.commit()
    conn.close()

    flash("Medicine marked as completed!")
    return redirect(url_for("home"))


@app.route("/delete/<int:medicine_id>", methods=["POST"])
def delete_medicine(medicine_id):

    conn = get_connection()

    conn.execute(
        "DELETE FROM medicines WHERE id = ?",
        (medicine_id,)
    )

    conn.commit()
    conn.close()

    flash("Medicine deleted!")
    return redirect(url_for("home"))


@app.route("/edit/<int:medicine_id>", methods=["GET", "POST"])
def edit_medicine(medicine_id):

    conn = get_connection()

    medicine = conn.execute(
        "SELECT * FROM medicines WHERE id = ?",
        (medicine_id,)
    ).fetchone()

    if medicine is None:
        conn.close()
        flash("Medicine not found.")
        return redirect(url_for("home"))

    if request.method == "POST":

        name = request.form["medicine_name"].strip()
        dosage = request.form["dosage"].strip()
        scheduled_at = request.form["scheduled_at"]

        if not name or not dosage or not scheduled_at:
            conn.close()
            flash("Please fill all fields.")
            return redirect(url_for("edit_medicine",
                                    medicine_id=medicine_id))

        conn.execute("""
            UPDATE medicines
            SET medicine_name = ?,
                dosage = ?,
                scheduled_at = ?,
                snoozed_until = NULL
            WHERE id = ?
        """, (name, dosage, scheduled_at, medicine_id))

        conn.commit()
        conn.close()

        flash("Medicine updated successfully!")
        return redirect(url_for("home"))

    conn.close()

    return render_template(
        "add_medicine.html",
        medicine=medicine
    )


@app.route("/snooze/<int:medicine_id>", methods=["POST"])
def snooze_medicine(medicine_id):

    conn = get_connection()

    snooze_time = (
        datetime.now() + timedelta(minutes=10)
    ).strftime("%Y-%m-%dT%H:%M")

    conn.execute("""
        UPDATE medicines
        SET snoozed_until = ?
        WHERE id = ? AND status = 'Pending'
    """, (snooze_time, medicine_id))

    conn.commit()
    conn.close()

    flash("Reminder snoozed for 10 minutes!")
    return redirect(url_for("home"))


@app.route("/history")
def history():

    search = request.args.get("search", "").strip()

    conn = get_connection()

    records = conn.execute("""
        SELECT * FROM medicines
        WHERE status = 'Completed'
        AND medicine_name LIKE ?
        ORDER BY taken_at DESC
    """, (f"%{search}%",)).fetchall()

    conn.close()

    return render_template(
        "history.html",
        records=records,
        search=search
    )


@app.route("/api/due")
def due_reminders():

    now = current_time()

    conn = get_connection()

    medicines = conn.execute("""
        SELECT id, medicine_name, dosage,
               COALESCE(snoozed_until, scheduled_at) AS due_at
        FROM medicines
        WHERE status = 'Pending'
        AND COALESCE(snoozed_until, scheduled_at) <= ?
    """, (now,)).fetchall()

    conn.close()

    return jsonify([dict(item) for item in medicines])


if __name__ == "__main__":
    app.run(debug=True)
