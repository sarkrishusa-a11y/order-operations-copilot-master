# from fastapi import APIRouter, HTTPException, Depends
# from models.chat import ChatIn, ChatOut
# from models.comment import CommentType
# from db.messages_repository import message_repo
# from services.email_service import EmailService
# from services.comment_service import CommentService
# from api.dependencies import get_user_session
# from api.function_schemas import ALL_FUNCTIONS
# from openai import OpenAI
# import json

# router = APIRouter()
# email_service = EmailService()
# comment_service = CommentService()
# openai_client = OpenAI()

# @router.post("/api/chat", response_model=ChatOut)
# async def chat(
#     body: ChatIn,  # contains user message + any metadata
#     ctx=Depends(get_user_session)
# ):
#     user_id, session_id = ctx

#     # 1) Load + persist full history to this point
#     history = await message_repo.get_history(user_id, session_id)
#     messages = [{"role":m["role"],"content":m["content"]} for m in history]
#     messages.append({"role":"user","content":body.message})
#     await message_repo.create_message(user_id, session_id, "user", body.message)

#     # 2) Call the model with ALL functions
#     resp = await openai_client.chat.completions.create(
#         model="gpt-4",
#         messages=messages,
#         functions=ALL_FUNCTIONS,
#         function_call="auto"
#     )
#     msg = resp.choices[0].message

#     # 3) If the model decided to call a function:
#     if msg.function_call:
#         fn, args = msg.function_call.name, json.loads(msg.function_call.arguments)

#         # a) Run the function locally
#         if fn == "draft_email_template":
#             result = await email_service.draft_template(args["recipient"], args["context"])
#         elif fn == "draft_comment_template":
#             result = await comment_service.draft_template(args["context"])
#         elif fn == "send_email":
#             result = await email_service.send_email(**args)
#         elif fn == "add_comment":
#             result = await comment_service.add_comment(
#                 comment=args["comment"],
#                 commentable_type=args["commentable_type"],
#                 commentable_id=args["commentable_id"]
#             )

#         # b) Persist the function result as an “assistant” message
#         await message_repo.create_message(
#             user_id, session_id, "assistant", json.dumps({"function": fn, "result": result})
#         )

#         # c) Send the function result back into the model to generate a final reply
#         followup = await openai_client.chat.completions.create(
#             model="gpt-4",
#             messages=[
#                 *messages,
#                 {"role":"assistant","content":None,"function_call":msg.function_call},
#                 {"role":"function","name":fn,"content":json.dumps(result)},
#             ]
#         )
#         final = followup.choices[0].message.content
#         await message_repo.create_message(user_id, session_id, "assistant", final)
#         return ChatOut(reply=final, data=result)

#     else:
#         # 4) Pure assistant reply (no function call)
#         reply = msg.content
#         await message_repo.create_message(user_id, session_id, "assistant", reply)
#         return ChatOut(reply=reply)


# @router.post("/api/followup", response_model=FollowupActionOut)
# async def follow_action(body: FollowupActionIn, ctx=Depends(get_user_session)):
    # user_id, session_id = ctx

    # try:
    #     # 1) Fetch last 20 turns of chat
    #     history = await message_repo.get_history(user_id, session_id, limit=20)
    #     messages = []
    #     for m in history:
    #         messages.append({"role": m["role"], "content": m["content"]})

    #     # 2) Append this new follow‑up as a user message
    #     user_msg = body.details
    #     messages.append({"role": "user", "content": user_msg})
    #     # Persist it
    #     await message_repo.create_message(user_id, session_id, "user", user_msg)

    #     # 3) Call OpenAI with function definitions
    #     functions = [
    #         {
    #             "name": "draft_email",
    #             "description": "Create an email draft",
    #             "parameters": {
    #                 "type": "object",
    #                 "properties": {
    #                     "recipient": {"type": "string"},
    #                     "subject": {"type": "string"},
    #                     "body": {"type": "string"},
    #                 },
    #                 "required": ["recipient", "subject", "body"],
    #             },
    #         },
    #         {
    #             "name": "add_comment",
    #             "description": "Add a comment to any module (ORDER, ITEM, SKU, TRACKING, SHIPMENT)",
    #             "parameters": {
    #                 "type": "object",
    #                 "properties": {
    #                     "commentable_type": {
    #                         "type": "string",
    #                         "enum": ["ITEM", "ORDER", "SKU", "TRACKING", "SHIPMENT"],
    #                     },
    #                     "commentable_id": {"type": "integer"},
    #                     "comment": {"type": "string"},
    #                 },
    #                 "required": ["commentable_type", "commentable_id", "comment"],
    #             },
    #         },
    #     ]
    #     resp = openai_client.chat.completions.create(
    #         model="gpt-4", messages=messages, functions=functions, function_call="auto"
    #     )

    #     msg = resp.choices[0].message
    #     fn_name = msg.function_call.name
    #     args = json.loads(msg.function_call.arguments)

    #     # 4) Dispatch to the correct service
    #     if fn_name == "draft_email":
    #         result = await email_service.send_email(
    #             args["recipient"], args["subject"], args["body"]
    #         )
    #         comment_text = f"Sent email to {args['recipient']}"
    #         action_status = "email_sent"
    #     if fn_name == "add_comment":  # add_comment
    #         await comment_service.add_comment(
    #             comment=args["comment"],
    #             commentable_type=CommentType(args["commentable_type"]),
    #             commentable_id=args["commentable_id"]
    #         )
    #         comment_text = args["comment"]
    #         action_status = "comment_added"

    #     # Persist assistant’s response & the comment
    #     await message_repo.create_message(
    #         user_id, session_id, "assistant", msg.content or fn_name
    #     )
    #     await comment_service.add_comment(body, comment_text)
    #     await message_repo.create_message(
    #         user_id, session_id, "assistant", comment_text
    #     )

    #     return FollowupActionOut(status=action_status, result=result)
    # except Exception as e:
    #     raise HTTPException(status_code=500, detail=str(e))
