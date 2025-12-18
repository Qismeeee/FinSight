"""
Content generation tasks for Financial Education Service
Handles content creation, caching, and automated content updates
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from celery import current_task
import redis
import requests
from ..core.celery import celery_app
from ..core.database import get_db
from ..core.config import settings
from ..models.models import EducationalContent
from ..services.content_service import ContentService
from ..services.generation_service import GenerationService

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, name="app.tasks.content_tasks.generate_personalized_content")
def generate_personalized_content(
    self,
    user_id: str,
    content_type: str,
    topic: str,
    difficulty_level: Optional[str] = None,
    learning_style: Optional[str] = None
) -> Dict[str, Any]:
    """Generate personalized financial education content"""
    try:
        self.update_state(
            state="PROCESSING",
            meta={"stage": "Loading user profile"}
        )

        # Get user preferences from auth service
        try:
            auth_response = requests.get(
                f"{settings.AUTH_SERVICE_URL}/api/v1/users/{user_id}",
                timeout=10
            )
            if auth_response.status_code != 200:
                raise ValueError(f"User {user_id} not found")

            user_data = auth_response.json()
            # Use user preferences if not explicitly provided
            difficulty_level = difficulty_level or user_data.get("difficulty_preference", "beginner")
            learning_style = learning_style or user_data.get("learning_style", "visual")
            profile_data = user_data.get("profile_data", {})
            progress_data = user_data.get("progress_data", {})
        except requests.RequestException as e:
            logger.warning(f"Failed to fetch user data: {e}. Using defaults.")
            difficulty_level = difficulty_level or "beginner"
            learning_style = learning_style or "visual"
            profile_data = {}
            progress_data = {}

        self.update_state(
            state="PROCESSING",
            meta={"stage": "Generating content outline"}
        )

        # Initialize generation service
        generation_service = GenerationService()

        # Generate content based on user profile
        content_outline = generation_service.generate_content_outline(
            topic=topic,
            content_type=content_type,
            difficulty_level=difficulty_level,
            learning_style=learning_style,
            user_context=profile_data
        )

        self.update_state(
            state="PROCESSING",
            meta={"stage": "Creating content"}
        )

        # Generate full content
        full_content = generation_service.generate_full_content(
            outline=content_outline,
            user_profile={
                "level": difficulty_level,
                "style": learning_style,
                "progress": progress_data
            }
        )

        # Cache the generated content
        cache_key = f"content:{user_id}:{hash(topic + content_type)}"
        _cache_content(cache_key, full_content)

        # Save content to database
        with get_db() as db:
            content_record = EducationalContent(
                title=full_content.get("title", f"{topic.title()} - {content_type.title()}"),
                content=str(full_content),
                category=content_type,
                summary=full_content.get("summary", ""),
                source_citation=f"Generated content for user {user_id}",
                is_verified=False
            )
            db.add(content_record)
            db.commit()

        return {
            "status": "success",
            "user_id": user_id,
            "content_id": str(content_record.id),
            "content": full_content,
            "title": content_record.title,
            "category": content_record.category
        }

    except Exception as e:
        logger.error(f"Error generating personalized content: {e}")
        self.update_state(
            state="FAILURE",
            meta={"error": str(e), "user_id": user_id, "topic": topic}
        )
        raise


@celery_app.task(bind=True, name="app.tasks.content_tasks.update_trending_topics")
def update_trending_topics(self) -> Dict[str, Any]:
    """Update trending financial topics based on user interactions"""
    try:
        self.update_state(
            state="PROCESSING",
            meta={"stage": "Analyzing user interactions"}
        )

        # Initialize content service
        content_service = ContentService()

        # Get trending topics from user data
        trending_data = content_service.analyze_trending_topics(
            lookback_days=7,
            min_interactions=10
        )

        self.update_state(
            state="PROCESSING",
            meta={"stage": "Generating content for trending topics"}
        )

        # Generate content for top trending topics
        generated_content = []
        for topic_data in trending_data["top_topics"][:5]:  # Top 5 topics
            topic = topic_data["topic"]
            popularity_score = topic_data["popularity_score"]

            # Generate content for different difficulty levels
            for difficulty in ["beginner", "intermediate", "advanced"]:
                content = _generate_trending_content(
                    topic=topic,
                    difficulty=difficulty,
                    popularity_score=popularity_score
                )
                if content:
                    generated_content.append(content)

        # Update trending topics cache
        _update_trending_cache(trending_data)

        return {
            "status": "success",
            "trending_data": trending_data,
            "generated_content_count": len(generated_content),
            "updated_at": datetime.utcnow().isoformat()
        }

    except Exception as e:
        logger.error(f"Error updating trending topics: {e}")
        self.update_state(
            state="FAILURE",
            meta={"error": str(e)}
        )
        raise


@celery_app.task(bind=True, name="app.tasks.content_tasks.optimize_content_performance")
def optimize_content_performance(
    self,
    content_id: str,
    performance_metrics: Dict[str, Any]
) -> Dict[str, Any]:
    """Optimize content based on performance metrics"""
    try:
        self.update_state(
            state="PROCESSING",
            meta={"stage": "Analyzing content performance"}
        )

        with get_db() as db:
            content = db.query(EducationalContent).filter(EducationalContent.id == content_id).first()
            if not content:
                raise ValueError(f"Content {content_id} not found")

            # Initialize generation service
            generation_service = GenerationService()

            # Analyze performance issues
            optimization_suggestions = generation_service.analyze_content_performance(
                content=content.content,
                metrics=performance_metrics,
                user_feedback=[]  # Feedback is stored separately in UserFeedback table
            )

            self.update_state(
                state="PROCESSING",
                meta={"stage": "Applying optimizations"}
            )

            # Apply optimizations if needed
            optimized_content = None
            if optimization_suggestions["needs_optimization"]:
                optimized_content = generation_service.optimize_content(
                    original_content=content.content,
                    suggestions=optimization_suggestions["suggestions"]
                )

            # Update content record
            if optimized_content:
                content.content = optimized_content
                content.updated_at = datetime.utcnow()
                # Note: Performance metrics and optimization details should be tracked in a separate table
                db.commit()

        return {
            "status": "success",
            "content_id": content_id,
            "optimized": bool(optimized_content),
            "optimization_suggestions": optimization_suggestions,
            "performance_metrics": performance_metrics
        }

    except Exception as e:
        logger.error(f"Error optimizing content performance: {e}")
        self.update_state(
            state="FAILURE",
            meta={"error": str(e), "content_id": content_id}
        )
        raise


@celery_app.task(name="app.tasks.content_tasks.cleanup_expired_cache")
def cleanup_expired_cache() -> Dict[str, Any]:
    """Clean up expired cached content"""
    try:
        # Initialize Redis connection
        redis_client = redis.from_url(settings.REDIS_URL)

        # Get all content cache keys
        content_keys = redis_client.keys("content:*")

        expired_count = 0
        for key in content_keys:
            # Check TTL
            ttl = redis_client.ttl(key)
            if ttl == -1:  # No expiration set, set default
                redis_client.expire(key, 3600)  # 1 hour
                expired_count += 1
            elif ttl == -2:  # Key exists but no TTL
                redis_client.delete(key)
                expired_count += 1

        redis_client.close()

        return {
            "status": "success",
            "keys_processed": len(content_keys),
            "expired_cleaned": expired_count,
            "cleaned_at": datetime.utcnow().isoformat()
        }

    except Exception as e:
        logger.error(f"Error cleaning up expired cache: {e}")
        raise


@celery_app.task(bind=True, name="app.tasks.content_tasks.batch_generate_content")
def batch_generate_content(
    self,
    topics: List[str],
    content_types: List[str],
    target_audience: str = "general"
) -> Dict[str, Any]:
    """Generate content in batch for multiple topics and types"""
    try:
        total_tasks = len(topics) * len(content_types)
        completed_tasks = 0
        generated_content = []

        for i, topic in enumerate(topics):
            for j, content_type in enumerate(content_types):
                task_index = i * len(content_types) + j
                progress = (task_index / total_tasks) * 100

                self.update_state(
                    state="PROCESSING",
                    meta={
                        "stage": f"Generating {content_type} for '{topic}'",
                        "progress": progress,
                        "completed": completed_tasks,
                        "total": total_tasks
                    }
                )

                # Generate content for general audience
                content = _generate_general_content(
                    topic=topic,
                    content_type=content_type,
                    target_audience=target_audience
                )

                if content:
                    generated_content.append(content)
                    completed_tasks += 1

        return {
            "status": "success",
            "total_requested": total_tasks,
            "completed_tasks": completed_tasks,
            "generated_content": generated_content,
            "batch_id": f"batch_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
        }

    except Exception as e:
        logger.error(f"Error in batch content generation: {e}")
        self.update_state(
            state="FAILURE",
            meta={"error": str(e)}
        )
        raise


# Helper methods
def _cache_content(cache_key: str, content: Dict[str, Any]):
    """Cache content with expiration"""
    try:
        redis_client = redis.from_url(settings.REDIS_URL)
        redis_client.setex(
            cache_key,
            3600,  # 1 hour
            str(content)
        )
        redis_client.close()
    except Exception as e:
        logger.warning(f"Failed to cache content: {e}")


def _update_trending_cache(trending_data: Dict[str, Any]):
    """Update trending topics cache"""
    try:
        redis_client = redis.from_url(settings.REDIS_URL)
        redis_client.setex(
            "trending_topics",
            1800,  # 30 minutes
            str(trending_data)
        )
        redis_client.close()
    except Exception as e:
        logger.warning(f"Failed to update trending cache: {e}")


def _generate_trending_content(topic: str, difficulty: str, popularity_score: float) -> Optional[Dict[str, Any]]:
    """Generate content for trending topic"""
    try:
        generation_service = GenerationService()
        content = generation_service.generate_trending_content(
            topic=topic,
            difficulty=difficulty,
            popularity_score=popularity_score
        )
        return content
    except Exception as e:
        logger.error(f"Error generating trending content for {topic}: {e}")
        return None


def _generate_general_content(topic: str, content_type: str, target_audience: str) -> Optional[Dict[str, Any]]:
    """Generate general content for topic and type"""
    try:
        generation_service = GenerationService()
        content = generation_service.generate_general_content(
            topic=topic,
            content_type=content_type,
            target_audience=target_audience
        )
        return content
    except Exception as e:
        logger.error(f"Error generating general content for {topic}: {e}")
        return None