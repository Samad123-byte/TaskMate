from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
from bson import ObjectId

app = FastAPI()

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# MongoDB Atlas connection
client = AsyncIOMotorClient("mongodb+srv://Samad098:acg4MvKL61e3Gk45@cluster0.x6b2vmd.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0")
db = client["devnotes"]

# Data models
class TodoIn(BaseModel):
    title: str
    content: str = ""
    completed: bool = False
    category: Optional[str] = "Personal"  # New: Work, Study, Personal
    due_date: Optional[str] = None  # New: ISO date string

class TodoOut(BaseModel):
    id: str
    title: str
    content: str
    completed: bool
    category: str
    due_date: Optional[str]
    created_at: str

class TodoUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    completed: Optional[bool] = None
    category: Optional[str] = None
    due_date: Optional[str] = None

# API endpoints
@app.get("/")
async def root():
    return {"message": "DevNotes API is running! ðŸš€"}

@app.post("/todos", response_model=TodoOut)
async def create_todo(todo: TodoIn):
    """Create a new todo"""
    todo_dict = todo.dict()
    todo_dict["created_at"] = datetime.now().isoformat()
    result = await db.todos.insert_one(todo_dict)
    
    return {
        "id": str(result.inserted_id),
        **todo_dict
    }

@app.get("/todos", response_model=List[TodoOut])
async def get_todos(
    completed: Optional[bool] = None,
    category: Optional[str] = None
):
    """Get all todos with optional filters"""
    query = {}
    if completed is not None:
        query["completed"] = completed
    if category:
        query["category"] = category
    
    todos = await db.todos.find(query).sort("created_at", -1).to_list(1000)
    return [
        {
            "id": str(todo["_id"]),
            "title": todo["title"],
            "content": todo.get("content", ""),
            "completed": todo.get("completed", False),
            "category": todo.get("category", "Personal"),
            "due_date": todo.get("due_date"),
            "created_at": todo.get("created_at", "")
        }
        for todo in todos
    ]

@app.patch("/todos/{todo_id}", response_model=TodoOut)
async def update_todo(todo_id: str, todo_update: TodoUpdate):
    """Update a todo (toggle completed, edit title/content/category/due_date)"""
    try:
        update_data = {k: v for k, v in todo_update.dict().items() if v is not None}
        
        if not update_data:
            raise HTTPException(status_code=400, detail="No fields to update")
        
        result = await db.todos.find_one_and_update(
            {"_id": ObjectId(todo_id)},
            {"$set": update_data},
            return_document=True
        )
        
        if not result:
            raise HTTPException(status_code=404, detail="Todo not found")
        
        return {
            "id": str(result["_id"]),
            "title": result["title"],
            "content": result.get("content", ""),
            "completed": result.get("completed", False),
            "category": result.get("category", "Personal"),
            "due_date": result.get("due_date"),
            "created_at": result.get("created_at", "")
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.delete("/todos/{todo_id}")
async def delete_todo(todo_id: str):
    """Delete a todo"""
    try:
        result = await db.todos.delete_one({"_id": ObjectId(todo_id)})
        
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Todo not found")
        
        return {"message": "Todo deleted successfully"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))