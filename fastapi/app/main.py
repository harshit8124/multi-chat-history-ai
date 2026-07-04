# # --------------------- import for fastapi ----------------------
from fastapi import FastAPI, Header, UploadFile, File
from pydantic import BaseModel
from db.mongodb.user_db import user_collection, user_auth, chat_collection, msg_collection
from app.router.user import router
from jose import jwt, ExpiredSignatureError, JWTError
import bcrypt
from datetime import datetime, timedelta, timezone
from bson import ObjectId

# # --------------------- import for rag ----------------------------
from sentence_transformers import SentenceTransformer
import fitz
from db.vectordb.db import collection

embedding_model = SentenceTransformer("all-MiniLM-L6-v2")

secret_key = "jsonwebtokenforauthentication"


app = FastAPI(title="learning fastapi")
app.include_router(router)

@app.on_event("startup")
# async def startup():
#     await user_collection.create_index("user_id", unique=True)

async def startup():
    await user_auth.create_index("email", unique=True)

@app.get('/api/')
def get_home():
    print("this is a home page")
    return({"msg":"this is a home page"})

# @app.post('/api/{data}')
# def parameter(data):
#     return({'msg':f"{data}"})

# @app.post('/api')
# def query_parameter(question):
#     return({"msg":f"{question}"})

# class UserData(BaseModel):
#     user_id:str
#     username: str
#     age: int
#     city: str

# @app.post('/api/add_user/')
# async def add_user_data(data:UserData):
#     # print(data)
#     try:
#         await user_collection.insert_one(data.dict())
#         return{"data":"saved"}
#     except:
#         return({"error"})

# @app.put('/api/update/')
# async def update_data(data:dict):
#     print(data)
#     user_id = data["user_id"]
#     update_user = await user_collection.update_one(
#         {'user_id':user_id},
#         {"$set":{'city':data['city']}}
#     )
#     print(update_user)
#     return({"msg":"update_user"})

# @app.delete('/api/delete/')
# async def delete_data(data:dict):
#     print(data)
#     user_id = data["user_id"]
#     delete_user = await user_collection.delete_one(
#         {"user_id":user_id}
#     )
#     print(delete_user)
#     return({"delete_user":"sucessfully"})


# # -------------------------- authentication ------------------------------
# # ------------- user process ---------------------
class usersignup(BaseModel):
    user_name:str
    email:str
    password:str

class userlogin(BaseModel):
    email:str
    password:str

class userresponse(BaseModel):
    id:str
    username:str
    email:str

@app.post('/api/singup/')
async def signup_func(data:usersignup):
    user_data = data.dict()
    # print(user_data)
    password = user_data["password"]
    hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
    # print(password, hashed_password)
    user_data["password"] = hashed_password.decode('utf-8')
    # print(user_data["password"])
    await user_auth.insert_one(user_data)
    return{"msg":"saved"}

def create_token(data:dict):
    payload = data.copy()
    payload["exp"] = int((datetime.now(timezone.utc) + timedelta(minutes=30)).timestamp())
    # print(payload)
    token = jwt.encode(payload, secret_key)
    # print(token)
    return(token)


@app.post('/api/login/')
async def login_func(data:userlogin):
    user_data = data.dict()
    user_password = data.dict()
    # print(user_data)
    db_user = await user_auth.find_one(
        {'email':user_data['email']}
    )
    if db_user:
        # verify
        verify_password = bcrypt.checkpw(user_password["password"].encode(), db_user["password"].encode())
        user_id = str(db_user['_id'])
        print(user_id)
    if verify_password!=True:
        return("your password is invalid")
    
    # # create jwt token
    token = create_token({"email":db_user["email"], "password":db_user["password"]})
    return{"token":token, "user_id":user_id}

def verify_token(token):
    try:
        payload = jwt.decode(token, secret_key)
        print(payload)
        return(payload)
    except ExpiredSignatureError:
        print("token expire")
    except JWTError:
        print("invalid token")


# # ------------------- chat process -------------------------
class chat_validation(BaseModel):
    title:str

@app.post("/api/new_chat/")
async def about_func(authorization:str=Header(), user_id:str=Header()):
    token = authorization.split(" ")[1]
    payload = verify_token(token)
    if payload==None:
        return("create login")
    result = await chat_collection.insert_one({
        "user_id":user_id,
        "title":"new chat"
    })
    chat_id = result.inserted_id
    return({"chat_id":str(chat_id), "role":"user"})

class msg_data(BaseModel):
    content:str

def prompt_func(context, user_content, load_msg):
    return f"""
        You are a helpful AI assistant.

        Follow these rules:
        1. Answer the user's question accurately and clearly.
        2. Use the msg history to maintain conversation context.
        3. Use the retrieved context from the vector database only if it is relevant.
        4. If the retrieved context is not relevant, ignore it.
        5. If you don't know the answer, say you don't know instead of making up information.
        6. Keep responses concise unless the user asks for a detailed explanation.
        7. Use Markdown formatting where appropriate.

        ------------------------
        MSG History:
        {load_msg}

        ------------------------
        Retrieved Context:
        {context}

        ------------------------
        Current User Question:
        {user_content}

        ------------------------
        Answer:
    """


llm_model = "llama-3.3-70b-versatile"
api = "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"
from openai import OpenAI
client = OpenAI(
        api_key=api,
        base_url="https://api.groq.com/openai/v1"
    )
def generator(prompt: str):
    response = client.chat.completions.create(
        model=llm_model,
        messages=[
            {"role": "assistant", "content": prompt}
        ],
        temperature=0.2,
        top_p=0.5
    )

    role = response.choices[0].message.role, 
    answer = response.choices[0].message.content
    return (role, answer)


@app.post("/api/search_content/")
async def search_func(data:msg_data, chat_id:str=Header(), role:str=Header()):
    user_data = data
    user_content = user_data.content
    # print(user_content)
    await msg_collection.insert_one(
        {"chat_id":chat_id, "role":role, "content":user_content}
    )
    chat_title = user_content[:50]
    find_chat = await chat_collection.find_one(
        {"_id":ObjectId(chat_id)},
    )
    if find_chat['title']=="new chat":
        await chat_collection.update_one(
            {"_id":ObjectId(chat_id)},
            {"$set":{"title":chat_title}}
        )
    # return({"msg":"msg is saved"})
    # # -------------- RAG pipeline -----------------------
    embedding_data = embedding_model.encode(user_content).tolist()
    # print(embedding_data)
    results = collection.query(
        query_embeddings=embedding_data,
        n_results=2
    )
    # # ---------- load msg history ------------------
    load_history = await msg_collection.find(
        {"chat_id":chat_id}
    ).sort("_id", 1).to_list(length=20)
    # print(load_history[0])
    # return({"load_history":load_history})
    documents = results['documents'][0]
    context = "\n".join(documents)

    load_msg = []
    # print(load_history)
    for load_data in load_history:
        load_msg.append({
            "role":load_data['role'],
            'content':load_data['content']
        })
    # print(load_msg)
    # # ----------------- prompt function ---------------------
    prompt_results = prompt_func(context, user_content, load_msg)
    # print(prompt_results)
    # # ------------------ llms ----------------------
    role_answer, answer = generator(prompt_results)
    data_save = await msg_collection.insert_one({
        'chat_id':chat_id, 'role':role_answer[0], 'content':answer
    })
    return(answer)
    print(answer)



# # --------------------- upload pdf (ingest) ------------------------
def chunks_func(text_content, page_num, title):
    words = text_content.split()
    chunk_size = 15
    overlap = 5
    chunks = []
    metadatas = []
    for i in range(0, len(words), chunk_size-overlap):
        chunk = words[i:i+chunk_size]
        if not chunk:
            break
        chunks.append(" ".join(chunk))
        metadatas.append({
            "title":title,
            "page_num":page_num
        })
    return(chunks, metadatas)

def upsert_func(chunks, metadatas_store):
    embedding_chunks = embedding_model.encode(chunks).tolist()
    collection.upsert(
        documents=chunks,
        embeddings=embedding_chunks,
        ids=[f"{id}" for id in range(len(chunks))],
        metadatas=metadatas_store
    )
    # return(metadatas)

@app.post('/api/upload_pdf/')
async def injest_func(pdf_format: UploadFile = File(...)):
    pdf_bytes = await pdf_format.read()
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    text_line = ""
    for page_num, page in enumerate(doc):
        text = page.get_text()
        lines = text.split('\n')
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        title = lines[0]
        text_content = " ".join(lines[1:])
        # print("page_num", page_num+1)
        # print("title", title)
        # print(text_content)
        chunks,metadatas = chunks_func(text_content, page_num+1, title)
        # print(chunks, metadatas)
        # # ----------------------- store in vectore db ----------------
        chunks_store = upsert_func(chunks, metadatas)
        # print("data", collection.count())
        # print(chunks_store)
        # # ---------------- user query --------------------------