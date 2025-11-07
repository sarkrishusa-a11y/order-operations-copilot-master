from fastapi import APIRouter, Depends
from models.chat import ChatIn, ChatOut
from tools.dependencies import get_user_session
from chains.chat_chain import generate_draft
from db.messages_repository import message_repo

router = APIRouter()

@router.post("/api/chat", response_model=ChatOut)
async def chat_endpoint(body: ChatIn, ctx=Depends(get_user_session)):
    user_id, session_id = ctx

    # Persist user turn
    await message_repo.create_message(user_id, session_id, "user", body.query)

    # Generate the structured draft
    draft = await generate_draft(user_id, session_id, body.query)

    # Return reply + data
    return ChatOut(
        reply=draft["response"],
        data={
            "action_type":      draft["action_type"],
            "api_request":      draft["api_request"],
            "followup_actions": draft["followup_actions"],
        }
    )

# from fastapi import APIRouter, HTTPException, Depends
# from api.function_schemas import ALL_DRAFT_FUNCTIONS
# from models.chat import ChatIn, ChatOut
# from api.dependencies import get_user_session
# from db.messages_repository import message_repo
# from openai import OpenAI
# import json

# router = APIRouter()
# openai_client = OpenAI()

# @router.post("/api/chat", response_model=ChatOut)
# async def chat_endpoint(
#     body: ChatIn,
#     ctx = Depends(get_user_session)
# ):
#     user_id, session_id = ctx
#     # 1) Retrieve and append history
#     history = await message_repo.get_history(user_id, session_id)
#     messages = [{"role":m["role"],"content":m["content"]} for m in history]
#     messages.append({"role":"user","content":body.message})
#     await message_repo.create_message(user_id, session_id, "user", body.message)
#     resp = openai_client.chat.completions.create(
#         model="gpt-4",
#         messages=messages,
#         functions=ALL_DRAFT_FUNCTIONS,
#         function_call="auto",
#         temperature=0
#     )
#     msg = resp.choices[0].message
#     if msg.function_call.name == "draft_email_action":
#         args = json.loads(msg.function_call.arguments)
#         # args["api_request"], args["response"], args["followup_actions"]
#     elif msg.function_call.name == "draft_comment_action":
#         args = json.loads(msg.function_call.arguments)
#         # same shape for comments

#     args = json.loads(msg.function_call.arguments)
#     # 3) Persist draft response
#     await message_repo.create_message(user_id, session_id, "assistant", args.get("response", ""))

#     # 4) Return the draft and UI hints
#     return ChatOut(
#         reply=args.get("response", ""),
#         data={
#             "action_type":      args["action_type"],
#             "api_request":      args["api_request"],
#             "followup_actions": args["followup_actions"]
#         }
#     )

# from fastapi import APIRouter, HTTPException, Depends
# from models.chat import ChatIn, ChatOut
# from api.dependencies import get_user_session
# from db.messages_repository import message_repo
# from api.function_schemas import ALL_DRAFT_FUNCTIONS
# from langchain_openai import ChatOpenAI
# from langchain.schema import SystemMessage, HumanMessage, AIMessage
# from langchain.prompts import (
#     SystemMessagePromptTemplate,
#     HumanMessagePromptTemplate,
#     ChatPromptTemplate,
# )
# import json

# router = APIRouter()

# # Initialize LangChain Chat Model
# llm = ChatOpenAI(model_name="gpt-4", temperature=0)

# # System prompt to enforce function-calling schema
# SYSTEM_PROMPT = (
#     "You are a follow-up suggestion engine. "
#     "When asked to draft an email or comment, you MUST call exactly one of these functions: draft_email_action or draft_comment_action. "
#     "Return only a function_call with arguments matching the function schema, and do not output any free-form text."
# )

# @router.post("/api/chat", response_model=ChatOut)
# async def chat_endpoint(body: ChatIn, ctx=Depends(get_user_session)):
#     user_id, session_id = ctx

#     # Build messages: system + history + user
#     system_msg = SystemMessage(content=SYSTEM_PROMPT)
#     history = await message_repo.get_history(user_id, session_id)
#     history_msgs = []
#     for m in history:
#         if m["role"] == "user":
#             history_msgs.append(HumanMessage(content=m["content"]))
#         else:
#             history_msgs.append(AIMessage(content=m["content"]))
#     user_msg = HumanMessage(content=body.message)

#     messages = [system_msg] + history_msgs + [user_msg]
#     await message_repo.create_message(user_id, session_id, "user", body.message)

#     # Call LLM with draft functions
#     resp_msgs = await llm.apredict_messages(
#         messages=messages,
#         functions=ALL_DRAFT_FUNCTIONS,
#         function_call="auto"
#     )
#     msg = resp_msgs[-1]
#     if not msg.function_call:
#         raise HTTPException(status_code=500, detail="LLM did not call a draft function")

#     args = json.loads(msg.function_call.arguments)
#     action_type = "email" if msg.function_call.name == "draft_email_action" else "comment"
#     api_request = args.get("api_request", {})
#     response_md = args.get("response", "")
#     followups = args.get("followup_actions", [])

#     await message_repo.create_message(user_id, session_id, "assistant", response_md)
#     return ChatOut(reply=response_md, data={
#         "action_type": action_type,
#         "api_request": api_request,
#         "followup_actions": followups
#     })
