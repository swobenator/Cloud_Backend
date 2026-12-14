from sqlalchemy.orm import Session
import models, schemas
from database import SessionLocal, engine
from fastapi.middleware.cors import CORSMiddleware
import logging
import io
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Query
import pandas
import os
from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from sqlalchemy import or_, func
from sqlalchemy.exc import IntegrityError

from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

logging.basicConfig(filename='server.log', encoding='utf-8', level=logging.DEBUG)

#Create tables outside the test environment
#Tests use an isolated SQLite database instead
if os.getenv("APP_ENV") != "test":
    models.Base.metadata.create_all(bind=engine)

# Create the FastAPI application
app = FastAPI()

# Add CORS middleware to allow React frontend to connect
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # React's default port
    allow_credentials=True,
    allow_methods=["*"],  # Allow all HTTP methods
    allow_headers=["*"],  # Allow all headers
)

# Dependency to get database session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# HTTP Bearer authentication
bearer_scheme = HTTPBearer(auto_error=False)


def get_jwt_secret():
    secret = os.environ.get("JWT_SECRET_KEY")

    if not secret:
        raise HTTPException(
            status_code=500,
            detail="JWT signing key is not configured"
        )

    return secret


# Generate JWT token
def create_access_token(user_id: int):

    expires_at = datetime.now(timezone.utc) + timedelta(minutes=60)

    payload = {
        "sub": str(user_id),
        "exp": expires_at
    }

    return jwt.encode(
        payload,
        get_jwt_secret(),
        algorithm="HS256"
    )


#Retrieve the authenticated user
def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db)):

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"}
        )
    try:
        payload = jwt.decode(
            credentials.credentials,
            get_jwt_secret(),
            algorithms=["HS256"]
        )
        user_id = int(payload.get("sub"))
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    user = db.query(models.User).filter(
        models.User.id == user_id
    ).first()

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="User no longer exists"
        )
    return user


#Register User
@app.post(
    "/api/auth/register",
    response_model=schemas.UserResponse,
    status_code=201
)
def register_user(
    user: schemas.UserCreate,
    db: Session = Depends(get_db)
):

    username = user.username.strip().lower()
    email = user.email.strip().lower()

    existing_user = db.query(models.User).filter(
        or_(
            models.User.username == username,
            models.User.email == email
        )
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Username or email already registered"
        )

    password_hash = bcrypt.hashpw(
        user.password.encode("utf-8"),
        bcrypt.gensalt(rounds=12)
    ).decode("utf-8")

    new_user = models.User(
        username=username,
        email=email,
        password_hash=password_hash
    )

    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Username or email already registered"
        )

    return new_user


#Login User
@app.post(
    "/api/auth/login",
    response_model=schemas.TokenResponse
)
def login_user(
    credentials: schemas.LoginRequest,
    db: Session = Depends(get_db)
):

    identifier = credentials.identifier.strip().lower()

    user = db.query(models.User).filter(or_(models.User.username == identifier, models.User.email == identifier)).first()

    if user is None or not bcrypt.checkpw(credentials.password.encode("utf-8"), user.password_hash.encode("utf-8")):
        raise HTTPException(
            status_code=401,
            detail="Invalid username/email or password"
        )

    access_token = create_access_token(user.id)

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


#Get Current User Profile
@app.get("/api/users/me",response_model=schemas.UserResponse)
def get_my_profile(current_user: models.User = Depends(get_current_user)):
    return current_user



#Create Reaction Attempt
@app.post(
    "/api/reactions",
    response_model=schemas.ReactionAttemptResponse,
    status_code=201
)
def create_reaction(
    attempt: schemas.ReactionAttemptCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    db_attempt = models.ReactionAttempt(
        user_id=current_user.id,
        reaction_time_ms=attempt.reaction_time_ms
    )

    db.add(db_attempt)
    db.commit()
    db.refresh(db_attempt)

    return db_attempt


#Get Personal Reaction History
@app.get(
    "/api/reactions/me",
    response_model=list[schemas.ReactionAttemptResponse]
)
def get_reaction_history(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    return (
        db.query(models.ReactionAttempt)
        .filter(models.ReactionAttempt.user_id == current_user.id)
        .order_by(models.ReactionAttempt.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


#Get Personal Best
@app.get(
    "/api/reactions/best",
    response_model=schemas.ReactionBestResponse
)
def get_personal_best(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    best = (
        db.query(func.min(models.ReactionAttempt.reaction_time_ms))
        .filter(models.ReactionAttempt.user_id == current_user.id)
        .scalar()
    )

    return {"best_reaction_time_ms": best}


#Delete Own Reaction Attempt
@app.delete("/api/reactions/{attempt_id}")
def delete_reaction(
    attempt_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    attempt = (
        db.query(models.ReactionAttempt)
        .filter(
            models.ReactionAttempt.id == attempt_id,
            models.ReactionAttempt.user_id == current_user.id
        )
        .first()
    )

    if attempt is None:
        raise HTTPException(
            status_code=404,
            detail="Reaction attempt not found"
        )

    db.delete(attempt)
    db.commit()

    return {"message": "Reaction attempt deleted successfully"}


#Global Leaderboard
@app.get(
    "/api/leaderboard",
    response_model=list[schemas.LeaderboardEntry]
)
def get_leaderboard(
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db)
):
    results = (
        db.query(
            models.User.username,
            func.min(
                models.ReactionAttempt.reaction_time_ms
            ).label("best_reaction_time_ms")
        )
        .join(
            models.ReactionAttempt,
            models.User.id == models.ReactionAttempt.user_id
        )
        .group_by(
            models.User.id,
            models.User.username
        )
        .order_by(
            func.min(models.ReactionAttempt.reaction_time_ms).asc()
        )
        .limit(limit)
        .all()
    )

    return [
        {
            "rank": index + 1,
            "username": result.username,
            "best_reaction_time_ms": result.best_reaction_time_ms
        }
        for index, result in enumerate(results)
    ]


#User Performance Dashboard
@app.get(
    "/api/dashboard",
    response_model=schemas.DashboardResponse
)
def get_dashboard(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    stats = (
        db.query(
            func.count(models.ReactionAttempt.id),
            func.min(models.ReactionAttempt.reaction_time_ms),
            func.avg(models.ReactionAttempt.reaction_time_ms)
        )
        .filter(models.ReactionAttempt.user_id == current_user.id)
        .one()
    )

    recent_attempts = (
        db.query(models.ReactionAttempt)
        .filter(models.ReactionAttempt.user_id == current_user.id)
        .order_by(models.ReactionAttempt.created_at.desc())
        .limit(5)
        .all()
    )

    return {
        "total_attempts": stats[0],
        "best_reaction_time_ms": stats[1],
        "average_reaction_time_ms": (
            float(stats[2]) if stats[2] is not None else None
        ),
        "recent_attempts": recent_attempts
    }


# CREATE - Add a new item
@app.post("/items/", response_model=schemas.Item)
def create_item(item: schemas.ItemCreate, db: Session = Depends(get_db)):
    db_item = models.Item(**item.model_dump())
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    logging.info("CREATE : %s ", item)
    return db_item

# READ - Get all items
@app.get("/items/", response_model=list[schemas.Item])
def read_items(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    items = db.query(models.Item).offset(skip).limit(limit).all()
    return items

# READ - Get a single item by ID
@app.get("/items/{item_id}", response_model=schemas.Item)
def read_item(item_id: int, db: Session = Depends(get_db)):
    item = db.query(models.Item).filter(models.Item.id == item_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return item

# UPDATE - Update an existing item
@app.put("/items/{item_id}", response_model=schemas.Item)
def update_item(item_id: int, item: schemas.ItemCreate, db: Session = Depends(get_db)):
    db_item = db.query(models.Item).filter(models.Item.id == item_id).first()
    if db_item is None:
        raise HTTPException(status_code=404, detail="Item not found")

    for field, value in item.model_dump().items():
        setattr(db_item, field, value)

    db.commit()
    db.refresh(db_item)
    return db_item

# DELETE - Remove an item
@app.delete("/items/{item_id}")
def delete_item(item_id: int, db: Session = Depends(get_db)):
    item = db.query(models.Item).filter(models.Item.id == item_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")

    db.delete(item)
    db.commit()
    return {"message": "Item deleted successfully"}

@app.post("/send-csv")
def send_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    # 1. Validate file extension
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Invalid file format. Please upload a CSV.")

    try:
        # 2. Read file contents into memory
        contents = file.file.read()
        buffer = io.BytesIO(contents)
        
        # 3. Parse with Pandas
        df = pandas.read_csv(buffer)
        
        # 4. Iterate through rows and save them to the database
        # (Assuming your CSV headers match your database columns: 'name' and 'description')
        for _, row in df.iterrows():
            db_item = models.Item(
                name=str(row['name']),
                description=str(row['description']) if pandas.notna(row['description']) else ""
            )
            db.add(db_item)
            
        db.commit()
        return {"message": f"Successfully imported {len(df)} items from CSV."}

    except Exception as e:
        logging.error("CSV Upload Error: %s", str(e))
        raise HTTPException(status_code=500, detail=f"Failed to process CSV file: {str(e)}")
