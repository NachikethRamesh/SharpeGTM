"""LinkedIn API Simulator - serves dummy data matching LinkedIn REST API v2 format."""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import unquote

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from linkedin_sim.data import (
    POSTS,
    POST_METRICS,
    generate_comments,
    generate_reactions,
    get_post_by_urn,
)

logger = logging.getLogger(__name__)

app = FastAPI(title="LinkedIn API Simulator", version="0.1.0")


@app.get("/")
def root() -> dict[str, str]:
    return {
        "service": "LinkedIn API Simulator",
        "status": "running",
        "note": "This serves dummy LinkedIn data for the Social Attribution Engine.",
    }


# ── GET /rest/posts ──────────────────────────────────────────────────────
# Used by: official_api_adapter.py _fetch_organization_posts()

@app.get("/rest/posts")
def list_posts(
    author: str = Query(default=""),
    q: str = Query(default="author"),
    count: int = Query(default=25),
    start: int = Query(default=0),
) -> dict[str, Any]:
    """Return paginated organization posts."""
    page = POSTS[start : start + count]
    logger.info("GET /rest/posts author=%s start=%d count=%d -> %d elements", author, start, count, len(page))
    return {"elements": page}


# ── GET /rest/posts/{postUrn} ────────────────────────────────────────────
# Used by: org_api_adapter.py fetch_post_metadata()

@app.get("/rest/posts/{post_urn:path}")
def get_post(post_urn: str) -> JSONResponse:
    """Return a single post by URN."""
    decoded = unquote(post_urn)
    post = get_post_by_urn(decoded)
    if post is None:
        logger.warning("GET /rest/posts/%s -> 404", decoded)
        return JSONResponse(status_code=404, content={"message": f"Post not found: {decoded}"})
    logger.info("GET /rest/posts/%s -> found", decoded)
    return JSONResponse(content=post)


# ── GET /v2/organizationalEntityShareStatistics ──────────────────────────
# Used by: both adapters for post metrics

@app.get("/v2/organizationalEntityShareStatistics")
def get_share_statistics(
    request: Request,
    q: str = Query(default="organizationalEntity"),
    organizationalEntity: str = Query(default=""),
) -> dict[str, Any]:
    """Return metrics for requested share URNs."""
    # The shares[] param comes as "shares[]" in query string
    shares_param = request.query_params.getlist("shares[]")
    if not shares_param:
        shares_param = request.query_params.getlist("shares")

    elements = []
    for share_urn in shares_param:
        metrics = POST_METRICS.get(share_urn)
        if not metrics:
            # Fuzzy match: resolve non-standard URNs (e.g. "posts:slug_sim_post_001")
            post = get_post_by_urn(share_urn)
            if post:
                metrics = POST_METRICS.get(post["id"])
        if metrics:
            elements.append({"totalShareStatistics": metrics})

    logger.info(
        "GET /v2/organizationalEntityShareStatistics shares=%s -> %d elements",
        shares_param, len(elements),
    )
    return {"elements": elements}


# ── GET /v2/socialActions/{postUrn}/comments ─────────────────────────────
# Used by: both adapters for post comments

@app.get("/v2/socialActions/{post_urn:path}/comments")
def get_comments(
    post_urn: str,
    start: int = Query(default=0),
    count: int = Query(default=100),
) -> dict[str, Any]:
    """Return paginated comments for a post."""
    decoded = unquote(post_urn)
    post = get_post_by_urn(decoded)
    if post is None:
        return {"elements": [], "paging": {"total": 0}}

    all_comments = generate_comments(post["id"], post["createdAt"])
    page = all_comments[start : start + count]

    logger.info(
        "GET /v2/socialActions/%s/comments start=%d count=%d -> %d/%d",
        decoded, start, count, len(page), len(all_comments),
    )
    return {
        "elements": page,
        "paging": {"total": len(all_comments)},
    }


# ── GET /v2/socialActions/{postUrn}/likes ────────────────────────────────
# Used by: both adapters for post reactions

@app.get("/v2/socialActions/{post_urn:path}/likes")
def get_reactions(
    post_urn: str,
    start: int = Query(default=0),
    count: int = Query(default=100),
) -> dict[str, Any]:
    """Return paginated reactions for a post."""
    decoded = unquote(post_urn)
    post = get_post_by_urn(decoded)
    if post is None:
        return {"elements": [], "paging": {"total": 0}}

    all_reactions = generate_reactions(post["id"], post["createdAt"])
    page = all_reactions[start : start + count]

    logger.info(
        "GET /v2/socialActions/%s/likes start=%d count=%d -> %d/%d",
        decoded, start, count, len(page), len(all_reactions),
    )
    return {
        "elements": page,
        "paging": {"total": len(all_reactions)},
    }
