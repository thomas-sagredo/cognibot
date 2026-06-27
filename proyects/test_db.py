import json
from db import SessionLocal
from models import Chatbot
c = SessionLocal().query(Chatbot).first()
print(json.dumps(c.configuracion, indent=2))
