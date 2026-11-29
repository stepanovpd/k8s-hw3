from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models, schemas
from .database import get_db

app = FastAPI(title="User Service")


@app.post("/user", response_model=schemas.UserInDB, status_code=201)
def create_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    db_user = models.User(**user.dict())
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


@app.get("/user/{userId}", response_model=schemas.UserInDB)
def get_user(userId: int, db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.id == userId).first()
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return db_user


@app.put("/user/{userId}", response_model=schemas.UserInDB)
def update_user(userId: int, user: schemas.UserUpdate, db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.id == userId).first()
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")
    for key, value in user.dict(exclude_unset=True).items():
        setattr(db_user, key, value)
    db.commit()
    db.refresh(db_user)
    return db_user


@app.delete("/user/{userId}", status_code=204)
def delete_user(userId: int, db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.id == userId).first()
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")
    db.delete(db_user)
    db.commit()
    return
