
async function checkMedicineReminders() {

    try {

        const response = await fetch("/api/due");

        if (!response.ok) {
            return;
        }

        const medicines = await response.json();

        medicines.forEach(medicine => {

            const notificationKey =
                "medicine_" + medicine.id + "_" + medicine.due_at;

            if (localStorage.getItem(notificationKey)) {
                return;
            }

            if ("Notification" in window &&
                Notification.permission === "granted") {

                new Notification("Medicine Reminder 💊", {
                    body: "Time for " +
                          medicine.medicine_name +
                          " - " + medicine.dosage
                });

                localStorage.setItem(notificationKey, "shown");

            }

        });

    } catch (error) {
        console.error("Reminder checking failed:", error);
    }
}


// Ask permission after the user clicks the button
async function enableNotifications() {

    if (!("Notification" in window)) {
        alert("Browser notifications are not supported.");
        return;
    }

    const permission = await Notification.requestPermission();

    if (permission === "granted") {
        alert("Notifications enabled successfully!");
        checkMedicineReminders();
    } else {
        alert("Please allow notifications in your browser settings.");
    }
}


// Check immediately and then every 30 seconds
checkMedicineReminders();
setInterval(checkMedicineReminders, 30000);
