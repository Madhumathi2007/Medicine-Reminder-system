
async function updateStatus(id, time, status) {
    try {
        const response = await fetch("/update_status", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                id: id,
                time: time,
                status: status
            })
        });

        const result = await response.json();

        if (result.success) {
            alert("Dose marked as " + status);
            location.reload();
        } else {
            alert(result.message || "Unable to update dose.");
        }
    } catch (error) {
        alert("Server connection error.");
    }
}


async function enableNotifications() {
    if (!("Notification" in window)) {
        alert("Your browser does not support notifications.");
        return;
    }

    const permission = await Notification.requestPermission();

    if (permission === "granted") {
        alert("Medicine notifications enabled!");
        checkReminders();
    } else {
        alert("Please allow notifications in your browser settings.");
    }
}


async function checkReminders() {
    if (!("Notification" in window) ||
        Notification.permission !== "granted") {
        return;
    }

    try {
        const response = await fetch("/api/due");
        if (!response.ok) return;

        const medicines = await response.json();

        medicines.forEach(medicine => {
            const key = "medicine-" + medicine.id + "-" +
                        medicine.time + "-" +
                        new Date().toLocaleDateString();

            if (!localStorage.getItem(key)) {
                new Notification("Medicine Reminder 💊", {
                    body: "Time to take " + medicine.name +
                          " (" + medicine.dosage + ")"
                });

                localStorage.setItem(key, "sent");
            }
        });
    } catch (error) {
        console.error("Reminder check failed:", error);
    }
}


checkReminders();
setInterval(checkReminders, 30000);
