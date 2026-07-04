import chromadb

client = chromadb.PersistentClient('./chroma_db')
collection = client.get_or_create_collection("multi_chat")