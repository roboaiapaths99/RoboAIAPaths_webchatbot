const API_URL = "http://127.0.0.1:8000";

function login() {
    const usernameInput = document.getElementById("username");
    const passwordInput = document.getElementById("password");
    const loginMsg = document.getElementById("loginMsg");

    const username = usernameInput.value.trim();
    const password = passwordInput.value.trim();

    if (username === "admin" && password === "admin123") {
        localStorage.setItem("adminLogin", "true");
        window.location.href = "./dashboard.html";
    } else {
        loginMsg.innerText = "Invalid username or password";
    }
}

function checkLogin() {
    if (localStorage.getItem("adminLogin") !== "true") {
        window.location.href = "./index.html";
    }
}

function logout() {
    localStorage.removeItem("adminLogin");
    window.location.href = "./index.html";
}

function exportCSV() {
    window.open(`${API_URL}/admin/leads/export/csv`, "_blank");
}

function cleanPhone(phone) {
    if (!phone) return "";

    let cleaned = phone.toString().replace(/\D/g, "");

    if (cleaned.startsWith("91") && cleaned.length === 12) {
        return cleaned;
    }

    if (cleaned.length === 10) {
        return "91" + cleaned;
    }

    return cleaned;
}

function sendWhatsApp(phone, name, childClass, course) {
    const finalPhone = cleanPhone(phone);

    if (!finalPhone) {
        alert("Phone number not available");
        return;
    }

    const parentName = name && name !== "-" ? name : "Parent";
    const studentClass = childClass && childClass !== "-" ? childClass : "";
    const courseName = course && course !== "-" ? course : "RoboAIAPaths course";

    const message =
`Hello ${parentName} 👋

Thank you for contacting RoboAIAPaths.

We received your enquiry for ${courseName}${studentClass ? " for Class " + studentClass : ""}.

Our team will guide you with course details and demo class timing.

Regards,
RoboAIAPaths Team`;

    const whatsappURL = `https://wa.me/${finalPhone}?text=${encodeURIComponent(message)}`;

    window.open(whatsappURL, "_blank");
}

async function loadDashboard() {
    checkLogin();

    try {
        const response = await fetch(`${API_URL}/admin/stats`);
        const data = await response.json();

        document.getElementById("totalLeads").innerText = data.total_leads || 0;
        document.getElementById("totalChats").innerText = data.total_chats || 0;
        document.getElementById("todayLeads").innerText = data.today_leads || 0;
        document.getElementById("newLeads").innerText = data.new_leads || 0;
        document.getElementById("contactedLeads").innerText = data.contacted_leads || 0;
        document.getElementById("demoScheduled").innerText = data.demo_scheduled || 0;
        document.getElementById("joinedLeads").innerText = data.joined_leads || 0;
        document.getElementById("conversionRate").innerText = data.conversion_rate || 0;

    } catch (error) {
        alert("Backend not connected. Start FastAPI first.");
        console.error(error);
    }
}

async function loadLeads() {
    checkLogin();

    try {
        const searchInput = document.getElementById("searchInput");
        const statusFilter = document.getElementById("statusFilter");

        const search = searchInput ? searchInput.value.trim() : "";
        const status = statusFilter ? statusFilter.value : "All";

        const response = await fetch(
            `${API_URL}/admin/leads?search=${encodeURIComponent(search)}&status=${encodeURIComponent(status)}`
        );

        const data = await response.json();

        const table = document.getElementById("leadsTable");
        table.innerHTML = "";

        if (!data.leads || data.leads.length === 0) {
            table.innerHTML = `
                <tr>
                    <td colspan="10">No leads found</td>
                </tr>
            `;
            return;
        }

        data.leads.forEach((lead) => {
            const safeName = (lead.name || "-").replace(/'/g, "\\'");
            const safePhone = (lead.phone || "-").replace(/'/g, "\\'");
            const safeClass = (lead.child_class || "-").replace(/'/g, "\\'");
            const safeCourse = (lead.course_interest || "-").replace(/'/g, "\\'");

            table.innerHTML += `
                <tr>
                    <td>${lead.name || "-"}</td>
                    <td>${lead.phone || "-"}</td>
                    <td>${lead.child_class || "-"}</td>
                    <td>${lead.course_interest || "-"}</td>

                    <td>
                        <select onchange="updateLeadStatus('${lead._id}', this.value)">
                            <option value="New" ${lead.status === "New" ? "selected" : ""}>New</option>
                            <option value="Contacted" ${lead.status === "Contacted" ? "selected" : ""}>Contacted</option>
                            <option value="Demo Scheduled" ${lead.status === "Demo Scheduled" ? "selected" : ""}>Demo Scheduled</option>
                            <option value="Joined" ${lead.status === "Joined" ? "selected" : ""}>Joined</option>
                            <option value="Not Interested" ${lead.status === "Not Interested" ? "selected" : ""}>Not Interested</option>
                        </select>
                    </td>

                    <td>
                        <input
                            type="date"
                            class="date-input"
                            id="followup_${lead._id}"
                            value="${lead.followup_date || ""}"
                        >
                    </td>

                    <td>
                        <input
                            type="date"
                            class="date-input"
                            id="demo_${lead._id}"
                            value="${lead.demo_date || ""}"
                        >
                    </td>

                    <td>
                        <textarea
                            class="notes-box"
                            id="notes_${lead._id}"
                            placeholder="Add notes..."
                        >${lead.notes || ""}</textarea>
                    </td>

                    <td>${lead.created_at || "-"}</td>

                    <td>
                        <button class="save-btn" onclick="saveLeadCRM('${lead._id}')">Save</button>
                        <br>
                        <button class="whatsapp-btn" onclick="sendWhatsApp('${safePhone}', '${safeName}', '${safeClass}', '${safeCourse}')">WhatsApp</button>
                        <br>
                        <button class="delete-btn" onclick="deleteLead('${lead._id}')">Delete</button>
                    </td>
                </tr>
            `;
        });

    } catch (error) {
        alert("Unable to load leads");
        console.error(error);
    }
}

async function updateLeadStatus(leadId, status) {
    try {
        const response = await fetch(`${API_URL}/admin/leads/${leadId}/status`, {
            method: "PUT",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ status: status })
        });

        const data = await response.json();

        if (data.modified === 1 || data.message) {
            loadLeads();
        }

    } catch (error) {
        alert("Status update failed");
        console.error(error);
    }
}

async function saveLeadCRM(leadId) {
    try {
        const notes = document.getElementById(`notes_${leadId}`).value;
        const followupDate = document.getElementById(`followup_${leadId}`).value;
        const demoDate = document.getElementById(`demo_${leadId}`).value;

        const response = await fetch(`${API_URL}/admin/leads/${leadId}/crm`, {
            method: "PUT",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                notes: notes,
                followup_date: followupDate,
                demo_date: demoDate
            })
        });

        const data = await response.json();

        if (data.modified === 1 || data.message) {
            alert("Lead details saved");
            loadLeads();
        }

    } catch (error) {
        alert("Lead details save failed");
        console.error(error);
    }
}

async function deleteLead(leadId) {
    const confirmDelete = confirm("Are you sure you want to delete this lead?");

    if (!confirmDelete) {
        return;
    }

    try {
        const response = await fetch(`${API_URL}/admin/leads/${leadId}`, {
            method: "DELETE"
        });

        const data = await response.json();

        if (data.deleted === 1 || data.message) {
            alert("Lead deleted");
            loadLeads();
        }

    } catch (error) {
        alert("Delete failed");
        console.error(error);
    }
}

async function loadChats() {
    checkLogin();

    try {
        const response = await fetch(`${API_URL}/admin/chats`);
        const data = await response.json();

        const table = document.getElementById("chatsTable");
        table.innerHTML = "";

        if (!data.logs || data.logs.length === 0) {
            table.innerHTML = `
                <tr>
                    <td colspan="4">No chats found</td>
                </tr>
            `;
            return;
        }

        data.logs.forEach((chat) => {
            table.innerHTML += `
                <tr>
                    <td>${chat.user_message || "-"}</td>
                    <td>${chat.bot_reply || "-"}</td>
                    <td>${chat.lead_detected ? "Yes" : "No"}</td>
                    <td>${chat.created_at || "-"}</td>
                </tr>
            `;
        });

    } catch (error) {
        alert("Unable to load chats");
        console.error(error);
    }
}