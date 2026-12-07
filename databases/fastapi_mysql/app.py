from fastapi import FastAPI, Header, HTTPException, Depends  # FastAPI -> Creates the application # Header -> Reads request headers # HTTPException -> Raises HTTP exceptions # Depends -> Dependency injection
from fastapi import WebSocket, WebSocketDisconnect           # WebSocket -> Creates a WebSocket endpoint # WebSocketDisconnect -> Handles WebSocket disconnections # (WebSocket communication and disconnect handling) 
from fastapi.middleware.cors import CORSMiddleware           # CORS -> Cross-Origin Resource Sharing (CORS) middleware to allow cross-origin requests
from pydantic import BaseModel, field_validator              # Pydantic -> Data validation and settings management using Python type annotations # BaseModel -> Base class for creating data models # field_validator -> Validates individual fields in a model
from typing import Optional                                  # Optional -> Indicates that a value can be of a specified type or None i.e.; Marks a field as optional
from jose import jwt, JWTError                               # jose -> JavaScript Object Signing and Encryption (JOSE) library for handling JSON Web Tokens (JWT) # jwt -> Provides functions for encoding and decoding JWTs # JWTError -> Exception class for handling JWT-related errors
from datetime import datetime, timedelta, timezone           # datetime -> Provides classes for manipulating dates and times # timedelta -> Represents the difference between two dates or times # timezone -> Provides support for time zones
import mysql.connector                                       # mysql.connector -> MySQL database connector for Python
import bcrypt                                                # bcrypt -> Library for hashing and checking passwords using the bcrypt algorithm

# FastAPI Application (Creating an instance)
app = FastAPI() 
# app is the central object. Every endpoint, middleware and WebSocket route is registered on it: @app.post("/signup"), @app.get("/students") and so on.

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5501"], # If given 'https' instead of 'http', the frontemd cannot connect to the backend because the server is running on http and not https. So, the origin must match exactly.
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], # even here, If we remove 'DELETE' from the list, then the DELETE request will not work i.e.; we cannot delete a record. So, the methods must match exactly.
    allow_headers=["*"]
)

# JWT Configuration
SECRET_KEY = "my-secret-key-change-in-production"
ALGORITHM = "HS256"


# MySQL Connection
def get_db(): # Every endpoint that needs the database calls get_db()
    return mysql.connector.connect(
        host="localhost",      # Where MySQL is running
        user="root",           # MySQL username
        password="",           # MySQL password
        database="student_db"  # Database name
    )

# Pydantic Models
class User(BaseModel): # User model for signup and login
    username: str  # Username cannot be only numbers, validated in check_username
    password: str

    @field_validator("username")
    @classmethod
    def check_username(cls, value):
        if value.isdigit():
            raise ValueError("Username cannot contain only numbers")
        return value

class Student(BaseModel): # Student model for CRUD operations (POST, PUT)
    name: str
    age: int
    course: str


class UpdateStudent(BaseModel): # UpdateStudent model for CRUD operations (PATCH)
    name: Optional[str] = None  # UpdateStudent has optional fields because a PATCH request may contain only one field, such as {"age": 25}.
    age: Optional[int] = None
    course: Optional[str] = None


# SIGNUP - Register User
@app.post("/signup")
def signup(user: User):

    conn = get_db()
    cursor = conn.cursor()

    try:
        # Hash password
        hashed_password = bcrypt.hashpw(
            user.password.encode("utf-8"),
            bcrypt.gensalt()
        )

        cursor.execute(
            "INSERT INTO users (username, password) VALUES (%s, %s)",
            (user.username, hashed_password.decode("utf-8"))
        )

        conn.commit()

        return {"message": "User registered successfully"}

    except mysql.connector.IntegrityError:
        conn.rollback()
        raise HTTPException(
            status_code=409,
            detail="Username already exists"
        )

    finally:
        cursor.close()
        conn.close()


# LOGIN - Generate JWT Token
@app.post("/login")
def login(user: User):

    conn = get_db()
    cursor = conn.cursor(dictionary=True) # dictionary=True allows us to fetch rows as dictionaries instead of tuples, making it easier to access columns by name.

    try:
        cursor.execute(
            "SELECT * FROM users WHERE username=%s",
            (user.username,)
        )

        db_user = cursor.fetchone()

    finally:
        cursor.close()
        conn.close()

    if not db_user:
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    # Verify password
    if not bcrypt.checkpw(
        user.password.encode("utf-8"),
        db_user["password"].encode("utf-8")
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    # Generate JWT
    token = jwt.encode({
        "sub": user.username,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=30)
    }, SECRET_KEY, algorithm=ALGORITHM)

    return {
        "access_token": token,
        "token_type": "bearer"
    }


# JWT Verification
def verify_token(authorization: str = Header(...)):

    try:
        scheme, token = authorization.split()

        if scheme.lower() != "bearer":
            raise HTTPException(
                status_code=401,
                detail="Invalid token scheme"
            )

        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        username = payload.get("sub")

        if not username:
            raise HTTPException(
                status_code=401,
                detail="Invalid token"
            )

        return username

    except (JWTError, ValueError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )
# Except '/signup', '/login' and '/ws', all other endpoints require a valid JWT token in the 'Authorization' header in the format: 'Bearer <token>' and they have 'user=Depends(verify_token)' for dependency injection to verify the token and extract the username.

# GET - All Students (With Query Parameter)
@app.get("/students")
def get_students(
    course: Optional[str] = None,  # Query parameter to filter students by course # If course is provided, the SQL adds WHERE course=%s; Otherwise it runs SELECT * FROM students.
    user=Depends(verify_token)
):

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    try:
        if course:
            cursor.execute(
                "SELECT * FROM students WHERE course=%s",
                (course,)
            )
        else:
            cursor.execute("SELECT * FROM students")

        return cursor.fetchall()

    finally:
        cursor.close()
        conn.close()


# GET - Student by ID (With Path Parameter)
@app.get("/students/{id}")
def get_student(
    id: int,
    user=Depends(verify_token)
):

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT * FROM students WHERE id=%s",
            (id,)
        )

        data = cursor.fetchone()

        if not data:
            raise HTTPException(
                status_code=404,
                detail="Student not found"
            )

        return data

    finally:
        cursor.close()
        conn.close()


# POST - Create Student
@app.post("/students")
def create_student(
    student: Student,
    user=Depends(verify_token)
):

    conn = get_db()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "INSERT INTO students (name, age, course) VALUES (%s,%s,%s)",
            (student.name, student.age, student.course)
        )

        conn.commit()

        return {"message": "Student created successfully"}

    finally:
        cursor.close()
        conn.close()


# PUT - Full Update
@app.put("/students/{id}")
def update_student(
    id: int,
    student: Student,
    user=Depends(verify_token)
):

    conn = get_db()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "UPDATE students SET name=%s, age=%s, course=%s WHERE id=%s",
            (student.name, student.age, student.course, id)
        )
# after the UPDATE, we check if any rows were affected. if rowcount == 0, the code checks whether the student exists. # This matters because MySQl can report 0 changed rows when the new data is identical to the existing data, which is not the same as "student not found". 
        if cursor.rowcount == 0:
            cursor.execute(
                "SELECT id FROM students WHERE id=%s",
                (id,)
            )

            if cursor.fetchone() is None:
                raise HTTPException(
                    status_code=404,
                    detail="Student not found"
                )

        conn.commit()

        return {"message": "Student updated successfully"}

    finally:
        cursor.close()
        conn.close()


# PATCH - Partial Update
@app.patch("/students/{id}")
def patch_student(
    id: int,
    student: UpdateStudent,
    user=Depends(verify_token)
):

    data = student.model_dump(exclude_unset=True) # model_dump(exclude_unset=True) returns a dictionary of only the fields that were provided in the PATCH request, excluding any fields that were not set. This allows for partial updates, where only the specified fields are updated while leaving the others unchanged.

    if not data:
        raise HTTPException(
            status_code=400,
            detail="No data provided"
        )

    allowed_fields = {"name", "age", "course"}

    if not set(data).issubset(allowed_fields):
        raise HTTPException(
            status_code=400,
            detail="Invalid fields"
        )

    conn = get_db()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "SELECT id FROM students WHERE id=%s",
            (id,)
        )

        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=404,
                detail="Student not found"
            )

        fields = ", ".join(f"{key}=%s" for key in data)
        values = list(data.values()) + [id]

        cursor.execute(
            f"UPDATE students SET {fields} WHERE id=%s",
            values
        )

        conn.commit()

        return {"message": "Student partially updated"}

    finally:
        cursor.close()
        conn.close()


# DELETE - Student
@app.delete("/students/{id}")
def delete_student(
    id: int,
    user=Depends(verify_token)
):

    conn = get_db()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "DELETE FROM students WHERE id=%s",
            (id,)
        )

        if cursor.rowcount == 0: # it returns 404.
            raise HTTPException(
                status_code=404,
                detail="Student not found"
            )

        conn.commit()

        return {"message": "Student deleted successfully"}

    finally:
        cursor.close()
        conn.close()


# WEBSOCKET # (The WebSocket route does not verify the JWT. If WebSocket access needs authentication, it must be added separately.)
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):

    await websocket.accept()

    try:
        while True:
            message = await websocket.receive_text()

            await websocket.send_text(
                "Server received: " + message
            )

    except WebSocketDisconnect:
        print("Client disconnected")


if __name__ == "__main__":
    import uvicorn # uvicorn is an ASGI server that runs FastAPI applications. It is used to serve the FastAPI app and handle incoming HTTP requests.
    uvicorn.run(app, host="0.0.0.0", port=8000)
