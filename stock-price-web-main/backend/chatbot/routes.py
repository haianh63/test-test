from flask import Blueprint, request, jsonify
import os
from dotenv import load_dotenv
from chatbot.bot import RAGQuerySystem
load_dotenv()

API_KEY = os.getenv('HF_API_KEY')
VECTORDB_PATH = os.getenv('VECTORDB_PATH')
chatbot = Blueprint('chatbot', __name__)

# Lazy initialization - only create when first request comes
rag_system = None

def get_rag_system():
    global rag_system
    if rag_system is None:
        # Check if vectordb exists
        if not os.path.exists(VECTORDB_PATH):
            return None
        try:
            rag_system = RAGQuerySystem(
                api_key=API_KEY,
                vectordb_path=VECTORDB_PATH
            )
        except Exception as e:
            print(f"Failed to initialize RAG system: {e}")
            return None
    return rag_system

@chatbot.route("", methods=['POST'])
def getAnswer():
    system = get_rag_system()
    if system is None:
        return jsonify({
            "error": "Chatbot service is not available. Vector database not configured."
        }), 503
    
    data = request.json
    question = data.get("question")

    answer = system.ask(question)['answer']
    return jsonify(answer)
