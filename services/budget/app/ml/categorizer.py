import os
import json
import pickle
import logging
from typing import List, Tuple, Optional, Dict
import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score
from sqlalchemy.orm import Session
from datetime import datetime

from ..core.database import SessionLocal
from ..models.category import Category
from ..models.transaction import Transaction
from ..models.category_correction import CategoryCorrection
from ..schemas.category import TransactionPredict, CategoryPrediction, CategoryPredictionItem

logger = logging.getLogger(__name__)


FEATURE_VERSION = 2  # Bump when changing feature logic to invalidate old models


class CategoryPredictor:
    """ML-based transaction categorization service using TF-IDF + GradientBoosting"""
    
    def __init__(self, model_path: str = "models/category_predictor.pkl"):
        self.model_path = model_path
        self.model: Optional[Pipeline] = None
        self.category_mapping: Dict[str, str] = {}  # category_id -> category_name
        self.reverse_mapping: Dict[str, str] = {}  # category_name -> category_id
        self.is_trained = False
        self.feature_version = FEATURE_VERSION
        
        # Ensure model directory exists
        os.makedirs(os.path.dirname(model_path), exist_ok=True)
    
    def _prepare_features(self, description: str, amount: float, 
                         merchant_name: Optional[str] = None, 
                         mcc_code: Optional[int] = None) -> str:
        """Prepare text features for prediction"""
        features = [description.lower()]
        
        if merchant_name:
            features.append(merchant_name.lower())
        
        if mcc_code:
            features.append(f"mcc_{mcc_code}")
        
        # Add amount ranges as features
        # Use absolute value so income (negative) amounts are bucketed by magnitude
        try:
            magnitude = abs(float(amount))
            if magnitude < 100000:  # < 100K VND
                features.append("amount_small")
            elif magnitude < 500000:  # < 500K VND
                features.append("amount_medium")
            elif magnitude < 2000000:  # < 2M VND
                features.append("amount_large")
            else:
                features.append("amount_xlarge")
        except (ValueError, TypeError):
            features.append("amount_unknown")
        
        return " ".join(features)
    
    def _load_system_categories(self, db: Session) -> None:
        """Load system categories into mappings"""
        # Load from the standard categories table
        categories = db.query(Category).filter(Category.is_system_category == True).all()
        
        self.category_mapping = {str(cat.id): cat.name for cat in categories}
        self.reverse_mapping = {cat.name: str(cat.id) for cat in categories}
        
        # Bidirectional mapping between Vietnamese and English names
        # This ensures the ML model can always find the right ID regardless of DB language
        vietnam_names_map = {
            "Ăn uống & Đồ ăn": "Food & Dining",
            "Di chuyển & Giao thông": "Transportation",
            "Mua sắm & Tiêu dùng": "Shopping",
            "Hóa đơn & Tiện ích": "Bills & Utilities",
            "Giải trí & Nghỉ dưỡng": "Entertainment",
            "Y tế & Chăm sóc sức khỏe": "Healthcare",
            "Giáo dục & Học tập": "Education",
            "Chuyển tiền & Giao dịch": "Travel",
            "Thu nhập & Lương": "Income",
            "Khác & Chưa phân loại": "Other"
        }
        
        # Ensure BOTH English and Vietnamese names point to the same Category ID
        for vi_name, en_name in vietnam_names_map.items():
            if vi_name in self.reverse_mapping and en_name not in self.reverse_mapping:
                self.reverse_mapping[en_name] = self.reverse_mapping[vi_name]
            elif en_name in self.reverse_mapping and vi_name not in self.reverse_mapping:
                self.reverse_mapping[vi_name] = self.reverse_mapping[en_name]

        logger.info(f"Loaded {len(categories)} categories. Map size: {len(self.reverse_mapping)}")

    def _create_default_categories(self, db: Session) -> None:
        """Create default system categories if none exist"""
        existing_count = db.query(Category).filter(Category.is_system_category == True).count()
        
        if existing_count > 0:
            logger.info(f"Found {existing_count} existing system categories")
            return
        
        logger.info("No system categories found. Creating defaults...")
        default_categories = [
            {"name": "Food & Dining", "color": "#FF6B6B", "icon": "restaurant"},
            {"name": "Shopping", "color": "#4ECDC4", "icon": "shopping_bag"},
            {"name": "Transportation", "color": "#45B7D1", "icon": "directions_car"},
            {"name": "Entertainment", "color": "#96CEB4", "icon": "movie"},
            {"name": "Bills & Utilities", "color": "#FECA57", "icon": "receipt"},
            {"name": "Healthcare", "color": "#FF9FF3", "icon": "local_hospital"},
            {"name": "Education", "color": "#54A0FF", "icon": "school"},
            {"name": "Travel", "color": "#5F27CD", "icon": "flight"},
            {"name": "Income", "color": "#00D2D3", "icon": "account_balance"},
            {"name": "Other", "color": "#C4C4C4", "icon": "category"},
        ]
        
        for cat_data in default_categories:
            category = Category(
                name=cat_data["name"],
                color=cat_data["color"],
                icon=cat_data["icon"],
                is_system_category=True,
                category_type="income" if cat_data["name"] == "Income" else "expense"
            )
            db.add(category)
        
        db.commit()
        logger.info(f"Created {len(default_categories)} default system categories")

    def _generate_sample_data(self, db: Session) -> pd.DataFrame:
        """Generate sample training data if no real data exists"""
        # Ensure we have categories loaded first
        if not self.reverse_mapping:
            self._load_system_categories(db)
            
        sample_data = [
            # Food & Dining
            ("STARBUCKS", 4.75, "Starbucks", 5814, "Food & Dining"),
            ("MCDONALDS", 8.99, "McDonald's", 5814, "Food & Dining"),
            ("PIZZA HUT", 25.50, "Pizza Hut", 5814, "Food & Dining"),
            ("GROCERY STORE", 67.34, "Safeway", 5411, "Food & Dining"),
            ("Highlands Coffee", 60000, "Highlands", 5814, "Food & Dining"),
            ("The Coffee House", 45000, "TCH", 5814, "Food & Dining"),
            ("Phở 24", 55000, "Pho 24", 5814, "Food & Dining"),
            
            # Shopping
            ("AMAZON.COM", 29.99, "Amazon", 5969, "Shopping"),
            ("TARGET", 45.67, "Target", 5310, "Shopping"),
            ("WALMART", 78.23, "Walmart", 5310, "Shopping"),
            ("Siêu thị Coopmart", 150000, "Coopmart", 5411, "Shopping"),
            ("VinMart", 85000, "VinMart", 5411, "Shopping"),
            ("Shopee", 250000, "Shopee", 5311, "Shopping"),
            
            # Transportation
            ("SHELL GAS STATION", 35.00, "Shell", 5541, "Transportation"),
            ("UBER TRIP", 12.50, "Uber", 4121, "Transportation"),
            ("METRO TRANSIT", 2.75, "Metro", 4111, "Transportation"),
            ("Grab Ride", 42000, "Grab", 4121, "Transportation"),
            ("Gojek", 35000, "Gojek", 4121, "Transportation"),
            ("Xăng dầu Petrolimex", 500000, "Petrolimex", 5541, "Transportation"),
            
            # Entertainment
            ("NETFLIX", 15.99, "Netflix", 4899, "Entertainment"),
            ("AMC THEATERS", 24.50, "AMC", 7832, "Entertainment"),
            ("SPOTIFY", 9.99, "Spotify", 4899, "Entertainment"),
            ("CGV Cinema", 120000, "CGV", 7832, "Entertainment"),
            
            # Bills & Utilities
            ("ELECTRIC COMPANY", 89.45, "Electric Co", 4900, "Bills & Utilities"),
            ("INTERNET PROVIDER", 79.99, "Comcast", 4814, "Bills & Utilities"),
            ("WATER UTILITY", 45.67, "Water Dept", 4900, "Bills & Utilities"),
            ("Thanh toán tiền điện EVN", 1200000, "EVN", 4900, "Bills & Utilities"),
            
            # Income
            ("Salary", 20000000, "Company Inc", 6536, "Income"),
            ("Lương tháng", 15000000, "Freelance", 6536, "Income"),
            ("Bonus", 5000000, "Bonus", 6536, "Income"),
        ]
        
        data = []
        found_categories = set()
        for desc, amount, merchant, mcc, category_name in sample_data:
            category_id = self.reverse_mapping.get(category_name)
            if category_id:
                features = self._prepare_features(desc, amount, merchant, mcc)
                data.append({
                    'features': features,
                    'category_id': category_id,
                    'category_name': category_name
                })
                found_categories.add(category_name)
        
        logger.info(f"Generated {len(data)} sample records for {len(found_categories)} categories")
        return pd.DataFrame(data)
    
    def _load_training_data(self, db: Session) -> pd.DataFrame:
        """Load training data from database"""
        logger.info("Loading training data from database...")
        # Get transactions with categories
        query = db.query(Transaction, Category.name).join(
            Category, Transaction.category_id == Category.id
        ).filter(Transaction.category_id.isnot(None))
        
        data = []
        real_count = 0
        for transaction, category_name in query.all():
            features = self._prepare_features(
                transaction.description,
                float(transaction.amount),
                transaction.merchant_name,
                transaction.mcc_code
            )
            data.append({
                'features': features,
                'category_id': str(transaction.category_id),
                'category_name': category_name
            })
            real_count += 1
        
        # Add category corrections
        corrections = db.query(CategoryCorrection, Category.name).join(
            Category, CategoryCorrection.correct_category_id == Category.id
        ).all()
        
        for correction, category_name in corrections:
            try:
                transaction_data = json.loads(correction.transaction_data)
                features = self._prepare_features(
                    transaction_data.get('description', ''),
                    float(transaction_data.get('amount', 0)),
                    transaction_data.get('merchant_name'),
                    transaction_data.get('mcc_code')
                )
                data.append({
                    'features': features,
                    'category_id': str(correction.correct_category_id),
                    'category_name': category_name
                })
                real_count += 1
            except Exception as e:
                logger.warning(f"Failed to parse correction data: {e}")
        
        logger.info(f"Loaded {real_count} real transaction/correction records")
        
        df = pd.DataFrame(data)
        
        # Supplement with sample data to ensure variety and minimum count
        # We always add sample data for now to improve baseline performance
        sample_df = self._generate_sample_data(db)
        if len(df) > 0:
            df = pd.concat([df, sample_df], ignore_index=True)
        else:
            df = sample_df
        
        return df
    
    async def load_or_train_model(self) -> None:
        """Load existing model or train a new one"""
        try:
            # Try to load existing model
            if os.path.exists(self.model_path):
                logger.info(f"Checking existing model at {self.model_path}")
                with open(self.model_path, 'rb') as f:
                    model_data = pickle.load(f)
                
                # Check feature version compatibility
                saved_version = model_data.get('feature_version', 1)
                if saved_version == self.feature_version:
                    self.model = model_data['model']
                    self.category_mapping = model_data['category_mapping']
                    self.reverse_mapping = model_data['reverse_mapping']
                    self.is_trained = True
                    
                    # Ensure we have our Vietnamese mappings even for loaded models
                    self._load_system_categories(SessionLocal()) 
                    
                    logger.info(f"Successfully loaded model (v{saved_version}) from disk")
                    return
                else:
                    logger.info(f"Model version mismatch (saved={saved_version}, current={self.feature_version}). Retraining...")
        except Exception as e:
            logger.warning(f"Could not load existing model: {e}")
        
        # Train new model
        await self.train_model()

    async def train_model(self) -> None:
        """Train the categorization model"""
        logger.info("Starting ML model training process...")
        db = SessionLocal()
        try:
            # Load categories
            self._create_default_categories(db)
            self._load_system_categories(db)
            
            # Load training data
            df = self._load_training_data(db)
            
            if len(df) == 0:
                logger.error("❌ No training data (real or sample) available. Model cannot be trained.")
                return
            
            # Prepare features and labels
            X = df['features'].values
            y = df['category_name'].values
            
            # Create pipeline
            self.model = Pipeline([
                ('tfidf', TfidfVectorizer(
                    max_features=1000,
                    ngram_range=(1, 3),  # Increased for better Vietnamese context
                    stop_words=None      # Disable English stop words for Vietnamese
                )),
                ('classifier', GradientBoostingClassifier(
                    n_estimators=100,
                    learning_rate=0.1,
                    max_depth=4,
                    random_state=42
                ))
            ])
            
            # Train model
            distinct_labels = list(set(y))
            if len(distinct_labels) > 1:
                logger.info(f"Training on {len(X)} samples with {len(distinct_labels)} classes: {distinct_labels}")
                
                # Split and train
                X_train, X_test, y_train, y_test = train_test_split(
                    X, y, test_size=0.1, random_state=42, stratify=y
                )
                
                self.model.fit(X_train, y_train)
                
                # Evaluate
                y_pred = self.model.predict(X_test)
                accuracy = accuracy_score(y_test, y_pred)
                logger.info(f"✅ Training completed. Accuracy on test split: {accuracy:.3f}")
                
                # Save model
                model_data = {
                    'model': self.model,
                    'category_mapping': self.category_mapping,
                    'reverse_mapping': self.reverse_mapping,
                    'feature_version': self.feature_version,
                    'trained_at': datetime.now().isoformat(),
                    'accuracy': float(accuracy)
                }
                
                with open(self.model_path, 'wb') as f:
                    pickle.dump(model_data, f)
                
                self.is_trained = True
                logger.info(f"💾 Model saved to {self.model_path}")
            else:
                logger.error(f"❌ Insufficient category diversity. Found only one class: {distinct_labels}")
                
        except Exception as e:
            logger.error(f"❌ Error during model training: {e}", exc_info=True)
        finally:
            db.close()
    
    def predict_category(self, transaction: TransactionPredict) -> Optional[CategoryPrediction]:
        """Predict category for a transaction"""
        if not self.is_trained or not self.model:
            logger.warning("Predictor called but model not trained/loaded")
            return None
        
        try:
            # Prepare features
            features = self._prepare_features(
                transaction.description,
                float(transaction.amount or 0),
                transaction.merchant_name,
                transaction.mcc_code
            )
            
            # Get prediction probabilities
            probabilities = self.model.predict_proba([features])[0]
            classes = self.model.classes_
            
            # Sort by probability
            prob_pairs = list(zip(classes, probabilities))
            prob_pairs.sort(key=lambda x: x[1], reverse=True)
            
            # Get top prediction
            top_category_name = prob_pairs[0][0]
            top_confidence = prob_pairs[0][1]
            
            # DEBUG: Log what the model is thinking
            logger.info(f"ML thinking: '{transaction.description[:20]}...' -> {top_category_name} ({top_confidence:.2f})")
            
            top_category_id = self.reverse_mapping.get(top_category_name)
            
            if not top_category_id:
                logger.warning(f"Model predicted '{top_category_name}' but no ID found in reverse_mapping")
                # Try fallback: maybe the model predicted a name that exists but wasn't in top
                return None
            
            # Get alternative predictions
            alternatives = []
            for category_name, confidence in prob_pairs[1:4]:  # Top 3 alternatives
                category_id = self.reverse_mapping.get(category_name)
                if category_id and confidence > 0.05:
                    alternatives.append(CategoryPredictionItem(
                        category_id=category_id,
                        category_name=category_name,
                        confidence_score=round(float(confidence), 3)
                    ))
            
            return CategoryPrediction(
                category_id=top_category_id,
                category_name=top_category_name,
                confidence_score=round(float(top_confidence), 3),
                alternative_predictions=alternatives
            )
            
        except Exception as e:
            logger.error(f"Error predicting category: {e}", exc_info=True)
            return None
    
    def record_correction(self, correction_data: dict) -> None:
        """Record a category correction for future retraining"""
        db = SessionLocal()
        try:
            correction = CategoryCorrection(
                user_id=correction_data.get('user_id'),
                transaction_data=json.dumps(correction_data['transaction_data']),
                predicted_category_id=correction_data['predicted_category_id'],
                correct_category_id=correction_data['correct_category_id'],
                confidence_score=correction_data.get('confidence_score')
            )
            db.add(correction)
            db.commit()
            logger.info("Category correction recorded")
        except Exception as e:
            logger.error(f"Error recording correction: {e}")
        finally:
            db.close()