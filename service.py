from sqlalchemy.orm import Session, aliased
from database import SessionLocal
from sqlalchemy import and_, or_
from typing import *
from loguru import logger
from fastapi import Request, UploadFile, HTTPException, status
from fastapi.responses import RedirectResponse, StreamingResponse
import models, schemas
import boto3
import jwt
from datetime import datetime, timezone, date, time
import requests
import math
import os
import json
import random
import asyncio
from pathlib import Path
from dotenv import load_dotenv
from agents import (
    Agent,
    Runner,
    RunConfig,
    ModelSettings,
    InputGuardrail,
    OutputGuardrail,
)
import agent_session_store as store


load_dotenv()


def convert_to_datetime(date_string):
    if date_string is None:
        return datetime.now()
    if not date_string.strip():
        return datetime.now()
    if "T" in date_string:
        try:
            return datetime.fromisoformat(date_string.replace("Z", "+00:00"))
        except ValueError:
            date_part = date_string.split("T")[0]
            try:
                return datetime.strptime(date_part, "%Y-%m-%d")
            except ValueError:
                return datetime.now()
    else:
        # Try to determine format based on first segment
        parts = date_string.split("-")
        if len(parts[0]) == 4:
            # Likely YYYY-MM-DD format
            try:
                return datetime.strptime(date_string, "%Y-%m-%d")
            except ValueError:
                return datetime.now()

        # Try DD-MM-YYYY format
        try:
            return datetime.strptime(date_string, "%d-%m-%Y")
        except ValueError:
            return datetime.now()

        # Fallback: try YYYY-MM-DD if not already tried
        if len(parts[0]) != 4:
            try:
                return datetime.strptime(date_string, "%Y-%m-%d")
            except ValueError:
                return datetime.now()

        return datetime.now()


class SessionStoreAdapter:

    def load_session(self, session_id: str) -> dict:
        return store.load_session_memory(session_id)

    def save_session(self, session_id: str, data: dict) -> None:
        store.save_session_memory(session_id, data)


_memory_adapter = SessionStoreAdapter()


async def agent_create_session(body: str):
    """Start a new chat session."""
    meta = store.create_session(title=body, session_id=body)
    return meta


async def agent_get_history(session_id: str):
    """Return the human-readable message history for a session."""
    if not store.get_session(session_id):
        raise HTTPException(404, "Session not found")
    messages = store.get_chat_history(session_id)
    return {"session_id": session_id, "messages": messages}


async def _agent_generate_title(
    first_message: str, run_config: RunConfig, agent: Agent
) -> str:
    """Ask the LLM for a short 4-word session title from the first user message."""
    try:
        result = await asyncio.wait_for(
            Runner.run(
                agent,
                f"Give a 4-word title (no quotes, no punctuation) that summarises this message: {first_message[:300]}",
                run_config=run_config,
            ),
            timeout=15,
        )
        title = str(result.final_output).strip()[:60]
        return title if title else first_message[:40]
    except Exception:
        return first_message[:40]


async def delete_revenue_records_id(
    request: Request,
    db: Session,
    id: Union[int, float],
):

    query = db.query(models.RevenueRecords)
    query = query.filter(and_(models.RevenueRecords.id == id))

    record_to_delete = query.first()
    if record_to_delete:
        db.delete(record_to_delete)
        db.commit()
        revenue_records_deleted = record_to_delete.to_dict()
    else:
        revenue_records_deleted = record_to_delete

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"revenue_records_deleted": revenue_records_deleted},
    }
    return res


async def delete_content_posts_id(
    request: Request,
    db: Session,
    id: Union[int, float],
):

    query = db.query(models.ContentPosts)
    query = query.filter(and_(models.ContentPosts.id == id))

    record_to_delete = query.first()
    if record_to_delete:
        db.delete(record_to_delete)
        db.commit()
        content_posts_deleted = record_to_delete.to_dict()
    else:
        content_posts_deleted = record_to_delete

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"content_posts_deleted": content_posts_deleted},
    }
    return res


async def post_users(
    request: Request,
    db: Session,
    raw_data: schemas.PostUsers,
):
    email: str = raw_data.email
    password: str = raw_data.password
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    record_to_be_added = {
        "email": email,
        "password": password,
        "created_at_dt": created_at_dt,
    }
    new_users = models.Users(**record_to_be_added)
    db.add(new_users)
    db.commit()
    db.refresh(new_users)
    users_inserted_record = new_users.to_dict()

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"users_inserted_record": users_inserted_record},
    }
    return res


async def delete_brands_id(
    request: Request,
    db: Session,
    id: Union[int, float],
):

    query = db.query(models.Brands)
    query = query.filter(and_(models.Brands.id == id))

    record_to_delete = query.first()
    if record_to_delete:
        db.delete(record_to_delete)
        db.commit()
        brands_deleted = record_to_delete.to_dict()
    else:
        brands_deleted = record_to_delete

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"brands_deleted": brands_deleted},
    }
    return res


async def delete_users_id(
    request: Request,
    db: Session,
    id: Union[int, float],
):

    query = db.query(models.Users)
    query = query.filter(and_(models.Users.id == id))

    record_to_delete = query.first()
    if record_to_delete:
        db.delete(record_to_delete)
        db.commit()
        users_deleted = record_to_delete.to_dict()
    else:
        users_deleted = record_to_delete

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"users_deleted": users_deleted},
    }
    return res


async def get_revenue_records(
    request: Request,
    db: Session,
):

    query = db.query(models.RevenueRecords)

    revenue_records_all = query.all()
    revenue_records_all = (
        [new_data.to_dict() for new_data in revenue_records_all]
        if revenue_records_all
        else revenue_records_all
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"revenue_records_all": revenue_records_all},
    }
    return res


async def get_revenue_records_id(
    request: Request,
    db: Session,
    id: Union[int, float],
):

    query = db.query(models.RevenueRecords)
    query = query.filter(and_(models.RevenueRecords.id == id))

    revenue_records_one = query.first()

    revenue_records_one = (
        (
            revenue_records_one.to_dict()
            if hasattr(revenue_records_one, "to_dict")
            else vars(revenue_records_one)
        )
        if revenue_records_one
        else revenue_records_one
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"revenue_records_one": revenue_records_one},
    }
    return res


async def post_revenue_records(
    request: Request,
    db: Session,
    raw_data: schemas.PostRevenueRecords,
):
    user_id: Union[int, float] = raw_data.user_id
    campaign_id: Union[int, float] = raw_data.campaign_id
    source_type: str = raw_data.source_type
    amount: float = raw_data.amount
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    record_to_be_added = {
        "amount": amount,
        "user_id": user_id,
        "campaign_id": campaign_id,
        "source_type": source_type,
        "created_at_dt": created_at_dt,
    }
    new_revenue_records = models.RevenueRecords(**record_to_be_added)
    db.add(new_revenue_records)
    db.commit()
    db.refresh(new_revenue_records)
    revenue_records_inserted_record = new_revenue_records.to_dict()

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"revenue_records_inserted_record": revenue_records_inserted_record},
    }
    return res


async def put_revenue_records_id(
    request: Request,
    db: Session,
    raw_data: schemas.PutRevenueRecordsId,
):
    id: Union[int, float] = raw_data.id
    user_id: Union[int, float] = raw_data.user_id
    campaign_id: Union[int, float] = raw_data.campaign_id
    source_type: str = raw_data.source_type
    amount: float = raw_data.amount
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    query = db.query(models.RevenueRecords)
    query = query.filter(and_(models.RevenueRecords.id == id))
    revenue_records_edited_record = query.first()

    if revenue_records_edited_record:
        for key, value in {
            "id": id,
            "amount": amount,
            "user_id": user_id,
            "campaign_id": campaign_id,
            "source_type": source_type,
            "created_at_dt": created_at_dt,
        }.items():
            setattr(revenue_records_edited_record, key, value)

        db.commit()

        db.refresh(revenue_records_edited_record)

        revenue_records_edited_record = (
            revenue_records_edited_record.to_dict()
            if hasattr(revenue_records_edited_record, "to_dict")
            else vars(revenue_records_edited_record)
        )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"revenue_records_edited_record": revenue_records_edited_record},
    }
    return res


async def get_content_posts(
    request: Request,
    db: Session,
):

    query = db.query(models.ContentPosts)

    content_posts_all = query.all()
    content_posts_all = (
        [new_data.to_dict() for new_data in content_posts_all]
        if content_posts_all
        else content_posts_all
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"content_posts_all": content_posts_all},
    }
    return res


async def get_content_posts_id(
    request: Request,
    db: Session,
    id: Union[int, float],
):

    query = db.query(models.ContentPosts)
    query = query.filter(and_(models.ContentPosts.id == id))

    content_posts_one = query.first()

    content_posts_one = (
        (
            content_posts_one.to_dict()
            if hasattr(content_posts_one, "to_dict")
            else vars(content_posts_one)
        )
        if content_posts_one
        else content_posts_one
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"content_posts_one": content_posts_one},
    }
    return res


async def post_content_posts(
    request: Request,
    db: Session,
    raw_data: schemas.PostContentPosts,
):
    campaign_id: Union[int, float] = raw_data.campaign_id
    platform: str = raw_data.platform
    post_type: str = raw_data.post_type
    scheduled_dt: str = convert_to_datetime(raw_data.scheduled_dt)
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    record_to_be_added = {
        "platform": platform,
        "post_type": post_type,
        "campaign_id": campaign_id,
        "scheduled_dt": scheduled_dt,
        "created_at_dt": created_at_dt,
    }
    new_content_posts = models.ContentPosts(**record_to_be_added)
    db.add(new_content_posts)
    db.commit()
    db.refresh(new_content_posts)
    content_posts_inserted_record = new_content_posts.to_dict()

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"content_posts_inserted_record": content_posts_inserted_record},
    }
    return res


async def put_content_posts_id(
    request: Request,
    db: Session,
    raw_data: schemas.PutContentPostsId,
):
    id: Union[int, float] = raw_data.id
    campaign_id: Union[int, float] = raw_data.campaign_id
    platform: str = raw_data.platform
    post_type: str = raw_data.post_type
    scheduled_dt: str = convert_to_datetime(raw_data.scheduled_dt)
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    query = db.query(models.ContentPosts)
    query = query.filter(and_(models.ContentPosts.id == id))
    content_posts_edited_record = query.first()

    if content_posts_edited_record:
        for key, value in {
            "id": id,
            "platform": platform,
            "post_type": post_type,
            "campaign_id": campaign_id,
            "scheduled_dt": scheduled_dt,
            "created_at_dt": created_at_dt,
        }.items():
            setattr(content_posts_edited_record, key, value)

        db.commit()

        db.refresh(content_posts_edited_record)

        content_posts_edited_record = (
            content_posts_edited_record.to_dict()
            if hasattr(content_posts_edited_record, "to_dict")
            else vars(content_posts_edited_record)
        )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"content_posts_edited_record": content_posts_edited_record},
    }
    return res


async def get_brands(
    request: Request,
    db: Session,
):

    query = db.query(models.Brands)

    brands_all = query.all()
    brands_all = (
        [new_data.to_dict() for new_data in brands_all] if brands_all else brands_all
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"brands_all": brands_all},
    }
    return res


async def get_brands_id(
    request: Request,
    db: Session,
    id: Union[int, float],
):

    query = db.query(models.Brands)
    query = query.filter(and_(models.Brands.id == id))

    brands_one = query.first()

    brands_one = (
        (brands_one.to_dict() if hasattr(brands_one, "to_dict") else vars(brands_one))
        if brands_one
        else brands_one
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"brands_one": brands_one},
    }
    return res


async def post_brands(
    request: Request,
    db: Session,
    raw_data: schemas.PostBrands,
):
    user_id: Union[int, float] = raw_data.user_id
    brand_name: str = raw_data.brand_name
    contact_person: str = raw_data.contact_person
    rating: Union[int, float] = raw_data.rating
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    record_to_be_added = {
        "rating": rating,
        "user_id": user_id,
        "brand_name": brand_name,
        "created_at_dt": created_at_dt,
        "contact_person": contact_person,
    }
    new_brands = models.Brands(**record_to_be_added)
    db.add(new_brands)
    db.commit()
    db.refresh(new_brands)
    brands_inserted_record = new_brands.to_dict()

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"brands_inserted_record": brands_inserted_record},
    }
    return res


async def get_campaigns(
    request: Request,
    db: Session,
):

    query = db.query(models.Campaigns)

    campaigns_all = query.all()
    campaigns_all = (
        [new_data.to_dict() for new_data in campaigns_all]
        if campaigns_all
        else campaigns_all
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"campaigns_all": campaigns_all},
    }
    return res


async def get_campaigns_id(
    request: Request,
    db: Session,
    id: Union[int, float],
):

    query = db.query(models.Campaigns)
    query = query.filter(and_(models.Campaigns.id == id))

    campaigns_one = query.first()

    campaigns_one = (
        (
            campaigns_one.to_dict()
            if hasattr(campaigns_one, "to_dict")
            else vars(campaigns_one)
        )
        if campaigns_one
        else campaigns_one
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"campaigns_one": campaigns_one},
    }
    return res


async def post_campaigns(
    request: Request,
    db: Session,
    raw_data: schemas.PostCampaigns,
):
    brand_id: Union[int, float] = raw_data.brand_id
    title: str = raw_data.title
    status: str = raw_data.status
    total_value: float = raw_data.total_value
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    record_to_be_added = {
        "title": title,
        "status": status,
        "brand_id": brand_id,
        "total_value": total_value,
        "created_at_dt": created_at_dt,
    }
    new_campaigns = models.Campaigns(**record_to_be_added)
    db.add(new_campaigns)
    db.commit()
    db.refresh(new_campaigns)
    campaigns_inserted_record = new_campaigns.to_dict()

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"campaigns_inserted_record": campaigns_inserted_record},
    }
    return res


async def put_campaigns_id(
    request: Request,
    db: Session,
    raw_data: schemas.PutCampaignsId,
):
    id: Union[int, float] = raw_data.id
    brand_id: Union[int, float] = raw_data.brand_id
    title: str = raw_data.title
    status: str = raw_data.status
    total_value: float = raw_data.total_value
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    query = db.query(models.Campaigns)
    query = query.filter(and_(models.Campaigns.id == id))
    campaigns_edited_record = query.first()

    if campaigns_edited_record:
        for key, value in {
            "id": id,
            "title": title,
            "status": status,
            "brand_id": brand_id,
            "total_value": total_value,
            "created_at_dt": created_at_dt,
        }.items():
            setattr(campaigns_edited_record, key, value)

        db.commit()

        db.refresh(campaigns_edited_record)

        campaigns_edited_record = (
            campaigns_edited_record.to_dict()
            if hasattr(campaigns_edited_record, "to_dict")
            else vars(campaigns_edited_record)
        )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"campaigns_edited_record": campaigns_edited_record},
    }
    return res


async def get_users(
    request: Request,
    db: Session,
):

    query = db.query(models.Users)

    users_all = query.all()
    users_all = (
        [new_data.to_dict() for new_data in users_all] if users_all else users_all
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"users_all": users_all},
    }
    return res


async def get_users_id(
    request: Request,
    db: Session,
    id: Union[int, float],
):

    query = db.query(models.Users)
    query = query.filter(and_(models.Users.id == id))

    users_one = query.first()

    users_one = (
        (users_one.to_dict() if hasattr(users_one, "to_dict") else vars(users_one))
        if users_one
        else users_one
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"users_one": users_one},
    }
    return res


async def put_users_id(
    request: Request,
    db: Session,
    raw_data: schemas.PutUsersId,
):
    id: Union[int, float] = raw_data.id
    email: str = raw_data.email
    password: str = raw_data.password
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    query = db.query(models.Users)
    query = query.filter(and_(models.Users.id == id))
    users_edited_record = query.first()

    if users_edited_record:
        for key, value in {
            "id": id,
            "email": email,
            "password": password,
            "created_at_dt": created_at_dt,
        }.items():
            setattr(users_edited_record, key, value)

        db.commit()

        db.refresh(users_edited_record)

        users_edited_record = (
            users_edited_record.to_dict()
            if hasattr(users_edited_record, "to_dict")
            else vars(users_edited_record)
        )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"users_edited_record": users_edited_record},
    }
    return res


async def delete_campaigns_id(
    request: Request,
    db: Session,
    id: Union[int, float],
):

    query = db.query(models.Campaigns)
    query = query.filter(and_(models.Campaigns.id == id))

    record_to_delete = query.first()
    if record_to_delete:
        db.delete(record_to_delete)
        db.commit()
        campaigns_deleted = record_to_delete.to_dict()
    else:
        campaigns_deleted = record_to_delete

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"campaigns_deleted": campaigns_deleted},
    }
    return res


async def put_brands_id(
    request: Request,
    db: Session,
    raw_data: schemas.PutBrandsId,
):
    id: Union[int, float] = raw_data.id
    user_id: Union[int, float] = raw_data.user_id
    brand_name: str = raw_data.brand_name
    contact_person: str = raw_data.contact_person
    rating: Union[int, float] = raw_data.rating
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    query = db.query(models.Brands)
    query = query.filter(and_(models.Brands.id == id))
    brands_edited_record = query.first()

    if brands_edited_record:
        for key, value in {
            "id": id,
            "rating": rating,
            "user_id": user_id,
            "brand_name": brand_name,
            "created_at_dt": created_at_dt,
            "contact_person": contact_person,
        }.items():
            setattr(brands_edited_record, key, value)

        db.commit()

        db.refresh(brands_edited_record)

        brands_edited_record = (
            brands_edited_record.to_dict()
            if hasattr(brands_edited_record, "to_dict")
            else vars(brands_edited_record)
        )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"brands_edited_record": brands_edited_record},
    }
    return res
