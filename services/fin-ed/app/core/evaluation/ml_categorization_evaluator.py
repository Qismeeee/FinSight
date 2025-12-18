"""
ML Categorization Evaluation
Implements Section 5.4: MACHINE LEARNING CATEGORIZATION EVALUATION

Metrics:
- Accuracy, F1 (macro, weighted), Precision, Recall
- Per-class metrics
- Confusion Matrix
"""

import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
import numpy as np
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, classification_report
)

from app.core.evaluation.framework import (
    EvaluationFramework, EvaluationConfig, EvaluationComponent,
    MLClassificationMetrics
)

logger = logging.getLogger(__name__)


@dataclass
class CategorizationTestExample:
    """Single categorization test example"""
    text: str
    true_label: str
    category: str  # e.g., 'expense', 'income'


class MLCategorizationEvaluator:
    """ML categorization evaluator"""
    
    def __init__(self, config: EvaluationConfig):
        self.config = config
        self.framework = EvaluationFramework(config)
    
    async def evaluate(
        self,
        true_labels: List[str],
        predicted_labels: List[str],
        class_names: List[str]
    ) -> MLClassificationMetrics:
        """
        Evaluate categorization performance.
        
        Args:
            true_labels: Ground truth labels
            predicted_labels: Predicted labels
            class_names: List of all class names
        
        Returns:
            MLClassificationMetrics
        """
        # Compute overall metrics
        accuracy = accuracy_score(true_labels, predicted_labels)
        macro_f1 = f1_score(true_labels, predicted_labels, average='macro', zero_division=0)
        weighted_f1 = f1_score(true_labels, predicted_labels, average='weighted', zero_division=0)
        precision = precision_score(true_labels, predicted_labels, average='macro', zero_division=0)
        recall = recall_score(true_labels, predicted_labels, average='macro', zero_division=0)
        
        # Per-class metrics
        per_class_metrics = {}
        precision_per_class = precision_score(
            true_labels, predicted_labels, average=None, zero_division=0, labels=class_names
        )
        recall_per_class = recall_score(
            true_labels, predicted_labels, average=None, zero_division=0, labels=class_names
        )
        f1_per_class = f1_score(
            true_labels, predicted_labels, average=None, zero_division=0, labels=class_names
        )
        
        for i, class_name in enumerate(class_names):
            per_class_metrics[class_name] = {
                'precision': float(precision_per_class[i]),
                'recall': float(recall_per_class[i]),
                'f1': float(f1_per_class[i])
            }
        
        # Confusion matrix
        cm = confusion_matrix(true_labels, predicted_labels, labels=class_names)
        
        # Class distribution
        from collections import Counter
        class_distribution = dict(Counter(true_labels))
        
        return MLClassificationMetrics(
            accuracy=float(accuracy),
            macro_f1=float(macro_f1),
            weighted_f1=float(weighted_f1),
            precision=float(precision),
            recall=float(recall),
            per_class_metrics=per_class_metrics,
            confusion_matrix=cm,
            class_distribution=class_distribution
        )
    
    async def run_batch_evaluation(
        self,
        dataset: List[CategorizationTestExample],
        predict_fn  # Function that takes text and returns predicted label
    ) -> Dict[str, Any]:
        """
        Run batch evaluation.
        
        Args:
            dataset: Test examples
            predict_fn: Function(text: str) -> str (predicted label)
        
        Returns:
            Evaluation summary
        """
        logger.info(f"Starting categorization evaluation: {len(dataset)} examples")
        
        true_labels = [ex.true_label for ex in dataset]
        predicted_labels = []
        
        for i, example in enumerate(dataset):
            if i % 100 == 0:
                logger.info(f"Processing {i}/{len(dataset)}")
            
            predicted = predict_fn(example.text)
            predicted_labels.append(predicted)
        
        # Get all unique class names
        all_classes = sorted(set(true_labels + predicted_labels))
        
        # Evaluate
        metrics = await self.evaluate(true_labels, predicted_labels, all_classes)
        
        # Generate classification report
        report = classification_report(
            true_labels, predicted_labels,
            labels=all_classes,
            output_dict=True,
            zero_division=0
        )
        
        summary = {
            'num_examples': len(dataset),
            'num_classes': len(all_classes),
            'accuracy': metrics.accuracy,
            'macro_f1': metrics.macro_f1,
            'weighted_f1': metrics.weighted_f1,
            'precision': metrics.precision,
            'recall': metrics.recall,
            'per_class_metrics': metrics.per_class_metrics,
            'class_distribution': metrics.class_distribution,
            'classification_report': report,
            'confusion_matrix': metrics.confusion_matrix.tolist()
        }
        
        # Save raw outputs
        self.framework.save_raw_outputs([
            {
                'text': ex.text,
                'true_label': ex.true_label,
                'predicted_label': pred
            }
            for ex, pred in zip(dataset, predicted_labels)
        ])
        
        self.framework.results = summary
        return summary

