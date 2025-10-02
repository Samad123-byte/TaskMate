from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from datetime import datetime, timedelta
from bson import ObjectId
from typing import List, Optional

from database import connect_to_mongo, close_mongo_connection, get_database
from auth import (
    verify_password,
    get_password_hash,
    create_access_token,
    get_current_user,
    ACCESS_TOKEN_EXPIRE_MINUTES
)
from models import (
    UserRegister,
    Token,
    UserResponse,
    TodoCreate,
    TodoUpdate,
    TodoResponse
)

app = FastAPI(title="DevNotes API", version="1.0.0")

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Events
@app.on_event("startup")
async def startup_db_client():
    await connect_to_mongo()

@app.on_event("shutdown")
async def shutdown_db_client():
    await close_mongo_connection()

# ==================== Root Endpoint ====================

@app.get("/")
async def root():
    return {
        "message": "DevNotes API is running!",
        "version": "1.0.0",
        "status": "healthy"
    }

# ==================== Authentication Endpoints ====================

@app.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserRegister):
    """Register a new user"""
    db = get_database()
    
    try:
        # Check if user already exists
        existing_user = await db.users.find_one({"email": user_data.email})
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )
        
        # Create new user
        hashed_password = get_password_hash(user_data.password)
        user_dict = {
            "email": user_data.email,
            "name": user_data.name,
            "hashed_password": hashed_password,
            "created_at": datetime.utcnow().isoformat(),
        }
        
        result = await db.users.insert_one(user_dict)
        user_id = str(result.inserted_id)
        
        # Create access token
        access_token = create_access_token(
            data={"sub": user_id},
            expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        )
        
        return Token(
            access_token=access_token,
            token_type="bearer",
            user=UserResponse(
                id=user_id,
                email=user_data.email,
                name=user_data.name
            )
        )
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"Registration error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Registration failed: {str(e)}"
        )

@app.post("/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """Login user with email and password"""
    db = get_database()
    
    try:
        # Find user by email
        user = await db.users.find_one({"email": form_data.username})
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Verify password
        if not verify_password(form_data.password, user["hashed_password"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Create access token
        access_token = create_access_token(
            data={"sub": str(user["_id"])},
            expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        )
        
        return Token(
            access_token=access_token,
            token_type="bearer",
            user=UserResponse(
                id=str(user["_id"]),
                email=user["email"],
                name=user["name"]
            )
        )
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"Login error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Login failed: {str(e)}"
        )

@app.get("/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    """Get current user information"""
    return UserResponse(
        id=str(current_user["_id"]),
        email=current_user["email"],
        name=current_user["name"]
    )

# ==================== Todo Endpoints ====================

@app.post("/todos", response_model=TodoResponse, status_code=status.HTTP_201_CREATED)
async def create_todo(
    todo_data: TodoCreate,
    current_user: dict = Depends(get_current_user)
):
    """Create a new todo for the authenticated user"""
    db = get_database()
    
    todo_dict = {
        **todo_data.dict(),
        "user_id": str(current_user["_id"]),
        "created_at": datetime.utcnow().isoformat(),
    }
    
    result = await db.todos.insert_one(todo_dict)
    
    return TodoResponse(
        id=str(result.inserted_id),
        **todo_dict
    )

@app.get("/todos", response_model=List[TodoResponse])
async def get_todos(
    current_user: dict = Depends(get_current_user),
    completed: Optional[bool] = None,
    category: Optional[str] = None
):
    """Get all todos for the authenticated user"""
    db = get_database()
    
    # Build query
    query = {"user_id": str(current_user["_id"])}
    if completed is not None:
        query["completed"] = completed
    if category:
        query["category"] = category
    
    # Fetch todos
    todos = await db.todos.find(query).sort("created_at", -1).to_list(1000)
    
    return [
        TodoResponse(
            id=str(todo["_id"]),
            title=todo["title"],
            content=todo.get("content", ""),
            completed=todo.get("completed", False),
            category=todo.get("category", "Personal"),
            due_date=todo.get("due_date"),
            created_at=todo.get("created_at", ""),
            user_id=todo["user_id"]
        )
        for todo in todos
    ]

@app.get("/todos/{todo_id}", response_model=TodoResponse)
async def get_todo(
    todo_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Get a specific todo by ID"""
    db = get_database()
    
    try:
        todo = await db.todos.find_one({
            "_id": ObjectId(todo_id),
            "user_id": str(current_user["_id"])
        })
        
        if not todo:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Todo not found"
            )
        
        return TodoResponse(
            id=str(todo["_id"]),
            title=todo["title"],
            content=todo.get("content", ""),
            completed=todo.get("completed", False),
            category=todo.get("category", "Personal"),
            due_date=todo.get("due_date"),
            created_at=todo.get("created_at", ""),
            user_id=todo["user_id"]
        )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid todo ID"
        )

@app.patch("/todos/{todo_id}", response_model=TodoResponse)
async def update_todo(
    todo_id: str,
    todo_update: TodoUpdate,
    current_user: dict = Depends(get_current_user)
):
    """Update a todo"""
    db = get_database()
    
    try:
        # Prepare update data
        update_data = {k: v for k, v in todo_update.dict().items() if v is not None}
        
        if not update_data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No fields to update"
            )
        
        # Check if todo exists and belongs to user
        todo = await db.todos.find_one({
            "_id": ObjectId(todo_id),
            "user_id": str(current_user["_id"])
        })
        
        if not todo:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Todo not found"
            )
        
        # Update todo
        await db.todos.update_one(
            {"_id": ObjectId(todo_id)},
            {"$set": update_data}
        )
        
        # Fetch updated todo
        updated_todo = await db.todos.find_one({"_id": ObjectId(todo_id)})
        
        return TodoResponse(
            id=str(updated_todo["_id"]),
            title=updated_todo["title"],
            content=updated_todo.get("content", ""),
            completed=updated_todo.get("completed", False),
            category=updated_todo.get("category", "Personal"),
            due_date=updated_todo.get("due_date"),
            created_at=updated_todo.get("created_at", ""),
            user_id=updated_todo["user_id"]
        )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

@app.delete("/todos/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_todo(
    todo_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Delete a todo"""
    db = get_database()
    
    try:
        result = await db.todos.delete_one({
            "_id": ObjectId(todo_id),
            "user_id": str(current_user["_id"])
        })
        
        if result.deleted_count == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Todo not found"
            )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

# ==================== Stats Endpoint ====================

@app.get("/todos/stats/summary")
async def get_todo_stats(current_user: dict = Depends(get_current_user)):
    """Get todo statistics for the authenticated user"""
    db = get_database()
    
    todos = await db.todos.find({"user_id": str(current_user["_id"])}).to_list(1000)
    
    total = len(todos)
    completed = sum(1 for todo in todos if todo.get("completed", False))
    active = total - completed
    
    return {
        "total": total,
        "active": active,
        "completed": completed,
        "completion_rate": round((completed / total * 100) if total > 0 else 0, 2)
    }