"""
Evaluation tasks for Financial Education Service
Handles user progress tracking, quiz evaluation, and analytics
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from celery import current_task
from ..core.celery import celery_app
from ..core.database import get_db
from ..models.models import EducationalContent, UserFeedback
from ..services.analytics_service import AnalyticsService
from ..services.evaluation_service import EvaluationService

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, name="app.tasks.evaluation_tasks.evaluate_quiz_submission")
def evaluate_quiz_submission(
    self,
    user_id: str,
    quiz_id: str,
    answers: List[Dict[str, Any]],
    time_spent_seconds: int
) -> Dict[str, Any]:
    """Evaluate quiz submission and calculate score"""
    try:
        self.update_state(
            state="PROCESSING",
            meta={"stage": "Loading quiz questions"}
        )

        # Initialize evaluation service
        evaluation_service = EvaluationService()

        # Load quiz questions and correct answers
        quiz_data = evaluation_service.load_quiz_data(quiz_id)
        if not quiz_data:
            raise ValueError(f"Quiz {quiz_id} not found")

        self.update_state(
            state="PROCESSING",
            meta={"stage": "Evaluating answers"}
        )

        # Evaluate each answer
        results = []
        correct_count = 0
        total_points = 0

        for i, user_answer in enumerate(answers):
            question_id = user_answer["question_id"]
            user_response = user_answer["answer"]

            # Get correct answer for this question
            question_data = next(
                (q for q in quiz_data["questions"] if q["id"] == question_id),
                None
            )

            if not question_data:
                continue

            # Evaluate answer
            evaluation = evaluation_service.evaluate_answer(
                question=question_data,
                user_answer=user_response,
                time_spent=time_spent_seconds / len(answers)  # Average time per question
            )

            results.append(evaluation)
            if evaluation["is_correct"]:
                correct_count += 1

            total_points += evaluation["points"]

            # Update progress
            progress = (i + 1) / len(answers) * 80
            self.update_state(
                state="PROCESSING",
                meta={
                    "stage": f"Evaluating question {i+1}/{len(answers)}",
                    "progress": progress,
                    "current_score": correct_count
                }
            )

        # Calculate final score
        total_possible = len(quiz_data["questions"])
        percentage_score = (correct_count / total_possible) * 100 if total_possible > 0 else 0

        # Determine performance level
        if percentage_score >= 90:
            performance_level = "excellent"
        elif percentage_score >= 75:
            performance_level = "good"
        elif percentage_score >= 60:
            performance_level = "satisfactory"
        else:
            performance_level = "needs_improvement"

        # Save results to database
        with get_db() as db:
            user = db.query(User).filter(User.id == user_id).first()
            if user:
                # Update user progress
                evaluation_service.update_user_progress(
                    user=user,
                    quiz_id=quiz_id,
                    score=percentage_score,
                    time_spent=time_spent_seconds
                )

                # Store detailed results
                result_record = Content(
                    user_id=user_id,
                    content_type="quiz_result",
                    title=f"Quiz Result - {quiz_data['title']}",
                    content={
                        "quiz_id": quiz_id,
                        "score": percentage_score,
                        "correct_answers": correct_count,
                        "total_questions": total_possible,
                        "total_points": total_points,
                        "performance_level": performance_level,
                        "time_spent_seconds": time_spent_seconds,
                        "detailed_results": results,
                        "completed_at": datetime.utcnow().isoformat()
                    },
                    metadata={
                        "quiz_category": quiz_data.get("category"),
                        "difficulty_level": quiz_data.get("difficulty", "medium")
                    }
                )
                db.add(result_record)
                db.commit()

        return {
            "status": "success",
            "quiz_id": quiz_id,
            "user_id": user_id,
            "score": percentage_score,
            "correct_answers": correct_count,
            "total_questions": total_possible,
            "total_points": total_points,
            "performance_level": performance_level,
            "time_spent_seconds": time_spent_seconds,
            "detailed_results": results,
            "recommendations": evaluation_service.generate_recommendations(
                quiz_data, results, performance_level
            )
        }

    except Exception as e:
        logger.error(f"Error evaluating quiz submission: {e}")
        self.update_state(
            state="FAILURE",
            meta={"error": str(e), "quiz_id": quiz_id, "user_id": user_id}
        )
        raise


@celery_app.task(bind=True, name="app.tasks.evaluation_tasks.calculate_user_progress")
def calculate_user_progress(self, user_id: str) -> Dict[str, Any]:
    """Calculate comprehensive user progress metrics"""
    try:
        self.update_state(
            state="PROCESSING",
            meta={"stage": "Loading user data"}
        )

        with get_db() as db:
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError(f"User {user_id} not found")

            # Initialize analytics service
            analytics_service = AnalyticsService()

            # Calculate various progress metrics
            self.update_state(
                state="PROCESSING",
                meta={"stage": "Calculating completion metrics"}
            )

            completion_metrics = analytics_service.calculate_completion_metrics(user_id)

            self.update_state(
                state="PROCESSING",
                meta={"stage": "Analyzing learning patterns"}
            )

            learning_patterns = analytics_service.analyze_learning_patterns(user_id)

            self.update_state(
                state="PROCESSING",
                meta={"stage": "Generating recommendations"}
            )

            recommendations = analytics_service.generate_personalized_recommendations(
                user_id, completion_metrics, learning_patterns
            )

            # Update user's progress record
            user.progress_updated_at = datetime.utcnow()
            user.current_level = completion_metrics.get("current_level", "beginner")
            user.total_points = completion_metrics.get("total_points", 0)
            db.commit()

            return {
                "status": "success",
                "user_id": user_id,
                "completion_metrics": completion_metrics,
                "learning_patterns": learning_patterns,
                "recommendations": recommendations,
                "calculated_at": datetime.utcnow().isoformat()
            }

    except Exception as e:
        logger.error(f"Error calculating user progress: {e}")
        self.update_state(
            state="FAILURE",
            meta={"error": str(e), "user_id": user_id}
        )
        raise


@celery_app.task(name="app.tasks.evaluation_tasks.generate_daily_analytics")
def generate_daily_analytics() -> Dict[str, Any]:
    """Generate daily analytics report for all users"""
    try:
        yesterday = datetime.utcnow().date() - timedelta(days=1)

        # Initialize analytics service
        analytics_service = AnalyticsService()

        # Generate daily report
        daily_report = analytics_service.generate_daily_report(yesterday)

        # Store report in database
        with get_db() as db:
            report_record = Content(
                user_id="system",
                content_type="daily_analytics",
                title=f"Daily Analytics Report - {yesterday}",
                content=daily_report,
                metadata={
                    "report_date": yesterday.isoformat(),
                    "generated_at": datetime.utcnow().isoformat(),
                    "total_users": daily_report.get("total_users", 0),
                    "total_interactions": daily_report.get("total_interactions", 0)
                }
            )
            db.add(report_record)
            db.commit()

        return {
            "status": "success",
            "report_date": yesterday.isoformat(),
            "daily_report": daily_report
        }

    except Exception as e:
        logger.error(f"Error generating daily analytics: {e}")
        raise


@celery_app.task(bind=True, name="app.tasks.evaluation_tasks.process_feedback")
def process_feedback(
    self,
    user_id: str,
    feedback_data: Dict[str, Any],
    feedback_type: str = "general"
) -> Dict[str, Any]:
    """Process user feedback and update recommendations"""
    try:
        self.update_state(
            state="PROCESSING",
            meta={"stage": "Analyzing feedback"}
        )

        # Store feedback in database
        with get_db() as db:
            feedback_record = Feedback(
                user_id=user_id,
                feedback_type=feedback_type,
                rating=feedback_data.get("rating"),
                comment=feedback_data.get("comment", ""),
                metadata={
                    "context": feedback_data.get("context", {}),
                    "submitted_at": datetime.utcnow().isoformat(),
                    "processed": False
                }
            )
            db.add(feedback_record)
            db.commit()

        # Analyze feedback and update user model
        self.update_state(
            state="PROCESSING",
            meta={"stage": "Updating user preferences"}
        )

        analytics_service = AnalyticsService()
        preference_updates = analytics_service.analyze_feedback_and_update_preferences(
            user_id, feedback_data
        )

        # Update user record
        with get_db() as db:
            user = db.query(User).filter(User.id == user_id).first()
            if user and preference_updates:
                if "learning_style" in preference_updates:
                    user.learning_style = preference_updates["learning_style"]
                if "difficulty_preference" in preference_updates:
                    user.difficulty_preference = preference_updates["difficulty_preference"]

                # Mark feedback as processed
                feedback_record.processed = True
                feedback_record.processed_at = datetime.utcnow()
                db.commit()

        return {
            "status": "success",
            "user_id": user_id,
            "feedback_type": feedback_type,
            "preference_updates": preference_updates,
            "feedback_id": str(feedback_record.id)
        }

    except Exception as e:
        logger.error(f"Error processing feedback: {e}")
        self.update_state(
            state="FAILURE",
            meta={"error": str(e), "user_id": user_id, "feedback_type": feedback_type}
        )
        raise


@celery_app.task(name="app.tasks.evaluation_tasks.cleanup_old_analytics")
def cleanup_old_analytics(days_to_keep: int = 90) -> Dict[str, Any]:
    """Clean up old analytics data"""
    try:
        cutoff_date = datetime.utcnow() - timedelta(days=days_to_keep)

        with get_db() as db:
            # Remove old analytics records
            old_analytics = db.query(Content).filter(
                Content.content_type == "daily_analytics",
                Content.created_at < cutoff_date
            ).delete()

            # Remove old feedback (keep important feedback)
            unimportant_feedback = db.query(Feedback).filter(
                Feedback.created_at < cutoff_date,
                Feedback.rating.in_([3, 4]),  # Keep neutral and negative feedback
                Feedback.processed == True
            ).delete()

            db.commit()

            return {
                "status": "success",
                "analytics_records_removed": old_analytics,
                "feedback_records_removed": unimportant_feedback,
                "cutoff_date": cutoff_date.isoformat()
            }

    except Exception as e:
        logger.error(f"Error cleaning up old analytics: {e}")
        raise