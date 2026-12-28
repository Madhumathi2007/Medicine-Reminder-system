from flask import Flask, render_template, request, redirect, url_for, flash
from database import create_database, get_connection
from datetime import datetime

app = Flask(__name__)
app.secret_key = "medicine_reminder_secret"

create_database()


@app.route("/")
def index():
    conn = get_connection()

    medicines = conn.execute("""
        SELECT * FROM medicines
        WHERE status = 'Pending'
        ORDER BY scheduled_at ASC
    """).fetchall()

    completed = conn.execute("""
        SELECT COUNT(*) FROM medicines
        WHERE status = 'Completed'
    """).fetchone()[0]

    pending = conn.execute("""
        SELECT COUNT(*) FROM medicines
        WHERE status = 'Pending'
    """).fetchone()[0]

    conn.close()

    return render_template(
        "index.html",
        medicines=medicines,
        completed=completed,
        pending=pending,
        now=datetime.now().strftime("%Y-%m-%dT%H:%M")
    )


@app.route("/add", methods=["GET", "POST"])
def add_medicine():

    if request.method == "POST":

        name = request.form.get("medicine_name", "").strip()
        dosage = request.form.get("dosage", "").strip()
        scheduled_at = request.form.get("scheduled_at", "").strip()

        if not name or not dosage or not scheduled_at:
            flash("Please fill in all fields.", "error")
            return redirect(url_for("add_medicine"))

        try:
            datetime.strptime(scheduled_at, "%Y-%m-%dT%H:%M")
        except ValueError:
            flash("Please enter a valid date and time.", "error")
            return redirect(url_for("add_medicine"))

        conn = get_connection()

        conn.execute("""
            INSERT INTO medicines
            (medicine_name, dosage, scheduled_at)
            VALUES (?, ?, ?)
        """, (name, dosage, scheduled_at))

        conn.commit()
        conn.close()

        flash("Medicine reminder added successfully!", "success")
        return redirect(url_for("index"))

    return render_template("add_medicine.html")


@app.route("/complete/<int:medicine_id>", methods=["POST"])
def complete_medicine(medicine_id):

    conn = get_connection()

    conn.execute("""
        UPDATE medicines
        SET status = 'Completed', taken_at = ?
        WHERE id = ? AND status = 'Pending'
    """, (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        medicine_id
    ))

    conn.commit()
    conn.close()

    flash("Medicine marked as completed!", "success")
    return redirect(url_for("index"))


@app.route("/delete/<int:medicine_id>", methods=["POST"])
def delete_medicine(medicine_id):

    conn = get_connection()

    conn.execute(
        "DELETE FROM medicines WHERE id = ?",
        (medicine_id,)
    )

    conn.commit()
    conn.close()

    flash("Medicine reminder deleted.", "success")
    return redirect(url_for("index"))


@app.route("/history")
def history():

    conn = get_connection()

    medicines = conn.execute("""
        SELECT * FROM medicines
        WHERE status = 'Completed'
        ORDER BY taken_at DESC
    """).fetchall()

    conn.close()

    return render_template("history.html", medicines=medicines)


if __name__ == "__main__":
    app.run(debug=True)