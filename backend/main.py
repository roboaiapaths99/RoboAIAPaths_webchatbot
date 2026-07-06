from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from datetime import datetime, date
from dotenv import load_dotenv
from pymongo import MongoClient
from bson import ObjectId
from google import genai
import os
import re
import csv
import io

load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise Exception("GEMINI_API_KEY not found in .env file")

gemini_client = genai.Client(api_key=GEMINI_API_KEY)

mongo = MongoClient(os.getenv("MONGO_URL", "mongodb://localhost:27017"))
db = mongo[os.getenv("DB_NAME", "roboaiapaths_chatbot")]

chat_logs = db["chat_logs"]
leads = db["leads"]


def load_knowledge():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    knowledge_path = os.path.join(base_dir, "knowledge", "roboaiapaths_knowledge.txt")

    try:
        with open(knowledge_path, "r", encoding="utf-8") as file:
            return file.read()
    except Exception as e:
        print("Knowledge file error:", e)
        return "RoboAIAPaths teaches Robotics, AI, Coding and STEM education."


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"


class LeadRequest(BaseModel):
    name: str
    phone: str
    child_class: str = ""
    course_interest: str = ""
    city: str = ""
    message: str = ""


class LeadStatusUpdate(BaseModel):
    status: str


class LeadCrmUpdate(BaseModel):
    notes: str = ""
    followup_date: str = ""
    demo_date: str = ""


def convert_id(document):
    document["_id"] = str(document["_id"])

    if "created_at" in document:
        document["created_at"] = str(document["created_at"])

    if "updated_at" in document:
        document["updated_at"] = str(document["updated_at"])

    return document


def extract_lead_simple(user_message):
    text = user_message.lower()

    phone_match = re.search(r"\b[6-9]\d{9}\b", user_message)
    phone = phone_match.group(0) if phone_match else ""

    name = ""
    name_match = re.search(
        r"(my name is|i am|name is)\s+([A-Za-z ]+)",
        user_message,
        re.IGNORECASE
    )

    if name_match:
        name = name_match.group(2).strip()

    child_class = ""
    class_match = re.search(
        r"(class|grade|standard)\s*([0-9]{1,2})",
        user_message,
        re.IGNORECASE
    )

    if class_match:
        child_class = class_match.group(2)

    course_interest = ""

    if "robotics" in text or "robot" in text:
        course_interest = "Robotics"
    elif "coding" in text or "code" in text:
        course_interest = "Coding"
    elif "ai" in text or "artificial intelligence" in text:
        course_interest = "AI"
    elif "stem" in text:
        course_interest = "STEM"

    return {
        "is_lead": bool(phone),
        "name": name,
        "phone": phone,
        "child_class": child_class,
        "course_interest": course_interest,
        "city": ""
    }


@app.get("/")
def home():
    return {
        "message": "RoboAIAPaths Gemini Chatbot Backend Running"
    }


@app.get("/test-gemini")
def test_gemini():
    try:
        response = gemini_client.models.generate_content(
            model="gemini-1.5-flash",
            contents="Say hello"
        )

        return {
            "status": "success",
            "reply": response.text
        }

    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


@app.get("/test-knowledge")
def test_knowledge():
    knowledge = load_knowledge()

    return {
        "status": "success",
        "characters_loaded": len(knowledge),
        "preview": knowledge[:500]
    }


@app.post("/chat")
def chat(req: ChatRequest):
    knowledge = load_knowledge()
    lead_data = extract_lead_simple(req.message)

    prompt = f"""
You are the official AI chatbot of RoboAIAPaths.

Use only the knowledge below to answer website visitors.

ROBOAIAPATHS KNOWLEDGE:
{knowledge}

USER MESSAGE:
{req.message}

RESPONSE RULES:
1. Reply in simple English or Hinglish.
2. Keep answer short and helpful.
3. If user asks about course, ask child's class or age.
4. If user wants demo class, ask for name, phone number, child class and course interest.
5. If user already shared name and phone number, thank them and say RoboAIAPaths team will contact them soon.
6. Do not give random information outside RoboAIAPaths.
7. Be friendly and professional.
"""

    try:
        response = gemini_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )

        bot_reply = response.text

    except Exception as e:
        print("Gemini Error:", str(e))

        if lead_data.get("is_lead") and lead_data.get("phone"):
            bot_reply = (
                "✅ Thank you! Your enquiry has been received. "
                "RoboAIAPaths team will contact you soon."
            )
        else:
            bot_reply = (
                "Sorry, our AI assistant is currently busy. "
                "Please try again after a few moments or contact us at +91 9990911093."
            )

    if lead_data.get("is_lead") and lead_data.get("phone"):
        try:
            leads.insert_one({
                "name": lead_data.get("name", ""),
                "phone": lead_data.get("phone", ""),
                "child_class": lead_data.get("child_class", ""),
                "course_interest": lead_data.get("course_interest", ""),
                "city": lead_data.get("city", ""),
                "message": req.message,
                "session_id": req.session_id,
                "status": "New",
                "notes": "",
                "followup_date": "",
                "demo_date": "",
                "created_at": datetime.now(),
                "updated_at": datetime.now()
            })

            if "thank" not in bot_reply.lower() and "enquiry" not in bot_reply.lower():
                bot_reply += (
                    "\n\n✅ Thank you! Your enquiry has been saved. "
                    "RoboAIAPaths team will contact you soon."
                )

        except Exception as lead_error:
            print("Lead Save Error:", lead_error)

    try:
        chat_logs.insert_one({
            "session_id": req.session_id,
            "user_message": req.message,
            "bot_reply": bot_reply,
            "lead_detected": lead_data.get("is_lead"),
            "created_at": datetime.now()
        })

    except Exception as db_error:
        print("MongoDB Error:", db_error)

    return {
        "reply": bot_reply
    }


@app.post("/lead")
def save_lead(req: LeadRequest):
    try:
        data = req.dict()
        data["status"] = "New"
        data["notes"] = ""
        data["followup_date"] = ""
        data["demo_date"] = ""
        data["created_at"] = datetime.now()
        data["updated_at"] = datetime.now()

        leads.insert_one(data)

        return {
            "message": "Lead saved successfully"
        }

    except Exception as e:
        return {
            "message": "Lead save failed",
            "error": str(e)
        }


@app.get("/admin/leads")
def admin_get_leads(
    search: str = Query("", description="Search by name, phone, course, class, message"),
    status: str = Query("", description="Filter by lead status")
):
    try:
        query = {}

        if status and status != "All":
            query["status"] = status

        if search:
            query["$or"] = [
                {"name": {"$regex": search, "$options": "i"}},
                {"phone": {"$regex": search, "$options": "i"}},
                {"child_class": {"$regex": search, "$options": "i"}},
                {"course_interest": {"$regex": search, "$options": "i"}},
                {"message": {"$regex": search, "$options": "i"}},
                {"city": {"$regex": search, "$options": "i"}},
            ]

        all_leads = []

        for lead in leads.find(query).sort("created_at", -1):
            all_leads.append(convert_id(lead))

        return {
            "total": len(all_leads),
            "leads": all_leads
        }

    except Exception as e:
        return {
            "message": "Failed to fetch admin leads",
            "error": str(e)
        }


@app.get("/admin/chats")
def admin_get_chats():
    try:
        logs = []

        for log in chat_logs.find().sort("created_at", -1).limit(200):
            logs.append(convert_id(log))

        return {
            "total": len(logs),
            "logs": logs
        }

    except Exception as e:
        return {
            "message": "Failed to fetch admin chats",
            "error": str(e)
        }


@app.get("/admin/stats")
def admin_stats():
    try:
        total_leads = leads.count_documents({})
        total_chats = chat_logs.count_documents({})
        new_leads = leads.count_documents({"status": "New"})
        contacted_leads = leads.count_documents({"status": "Contacted"})
        demo_scheduled = leads.count_documents({"status": "Demo Scheduled"})
        joined_leads = leads.count_documents({"status": "Joined"})
        not_interested = leads.count_documents({"status": "Not Interested"})

        today_start = datetime.combine(date.today(), datetime.min.time())

        today_leads = leads.count_documents({
            "created_at": {
                "$gte": today_start
            }
        })

        conversion_rate = 0
        if total_leads > 0:
            conversion_rate = round((joined_leads / total_leads) * 100, 2)

        return {
            "total_leads": total_leads,
            "total_chats": total_chats,
            "today_leads": today_leads,
            "new_leads": new_leads,
            "contacted_leads": contacted_leads,
            "demo_scheduled": demo_scheduled,
            "joined_leads": joined_leads,
            "not_interested": not_interested,
            "conversion_rate": conversion_rate
        }

    except Exception as e:
        return {
            "message": "Failed to fetch stats",
            "error": str(e)
        }


@app.put("/admin/leads/{lead_id}/status")
def update_lead_status(lead_id: str, req: LeadStatusUpdate):
    try:
        result = leads.update_one(
            {"_id": ObjectId(lead_id)},
            {
                "$set": {
                    "status": req.status,
                    "updated_at": datetime.now()
                }
            }
        )

        return {
            "message": "Lead status updated successfully",
            "modified": result.modified_count
        }

    except Exception as e:
        return {
            "message": "Failed to update lead status",
            "error": str(e)
        }


@app.put("/admin/leads/{lead_id}/crm")
def update_lead_crm(lead_id: str, req: LeadCrmUpdate):
    try:
        result = leads.update_one(
            {"_id": ObjectId(lead_id)},
            {
                "$set": {
                    "notes": req.notes,
                    "followup_date": req.followup_date,
                    "demo_date": req.demo_date,
                    "updated_at": datetime.now()
                }
            }
        )

        return {
            "message": "Lead CRM details updated successfully",
            "modified": result.modified_count
        }

    except Exception as e:
        return {
            "message": "Failed to update CRM details",
            "error": str(e)
        }


@app.delete("/admin/leads/{lead_id}")
def delete_lead(lead_id: str):
    try:
        result = leads.delete_one({"_id": ObjectId(lead_id)})

        return {
            "message": "Lead deleted successfully",
            "deleted": result.deleted_count
        }

    except Exception as e:
        return {
            "message": "Failed to delete lead",
            "error": str(e)
        }


@app.get("/admin/leads/export/csv")
def export_leads_csv():
    try:
        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "Name",
            "Phone",
            "Class",
            "Course",
            "City",
            "Status",
            "Notes",
            "Follow-up Date",
            "Demo Date",
            "Message",
            "Created At"
        ])

        for lead in leads.find().sort("created_at", -1):
            writer.writerow([
                lead.get("name", ""),
                lead.get("phone", ""),
                lead.get("child_class", ""),
                lead.get("course_interest", ""),
                lead.get("city", ""),
                lead.get("status", ""),
                lead.get("notes", ""),
                lead.get("followup_date", ""),
                lead.get("demo_date", ""),
                lead.get("message", ""),
                str(lead.get("created_at", ""))
            ])

        output.seek(0)

        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={
                "Content-Disposition": "attachment; filename=roboaiapaths_leads.csv"
            }
        )

    except Exception as e:
        return {
            "message": "CSV export failed",
            "error": str(e)
        }