from db import SessionLocal
from models import Conversation

db = SessionLocal()
db.query(Conversation).filter(Conversation.estado == 'active').update({'estado': 'completed'})
db.commit()
print("Zombie conversations fixed!")
