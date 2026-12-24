from app.database.base import Base
from app.database.session import engine
import app.models

def initialize_database():
    Base.metadata.create_all(bind=engine)
    print("Velvet Cinema database tables created successfully.")

if __name__ == "__main__":
    initialize_database()
