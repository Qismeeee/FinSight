#!/bin/bash
# Run Evaluation in Docker Container
# Chạy evaluation trong fin-ed-service container

COMPONENT=$1
DATASET=${2:-""}
OUTPUT_DIR=${3:-"results/evaluation"}
RUN_ID=${4:-""}

# Generate run ID if not provided
if [ -z "$RUN_ID" ]; then
    RUN_ID="eval_${COMPONENT}_$(date +%Y%m%d_%H%M%S)"
fi

echo "=== Running Evaluation in Docker ==="
echo "Component: $COMPONENT"
echo "Run ID: $RUN_ID"
echo ""

# Check if container is running
CONTAINER_NAME="fin-ed-service"
if ! docker ps --format "{{.Names}}" | grep -q "^${CONTAINER_NAME}$"; then
    echo "Error: Container $CONTAINER_NAME is not running!"
    echo "Please start it with: docker-compose up -d fin-ed"
    exit 1
fi

echo "✓ Container $CONTAINER_NAME is running"

# Determine dataset path
if [ -z "$DATASET" ]; then
    case $COMPONENT in
        rag)
            DATASET="data/eval/rag_test.jsonl"
            ;;
        text2sql)
            DATASET="data/eval/text2sql_test.jsonl"
            ;;
        ml_categorization)
            DATASET="data/eval/ml_test.jsonl"
            ;;
    esac
fi

# Create output directory
mkdir -p "$OUTPUT_DIR"

echo "Dataset: $DATASET"
echo "Output: $OUTPUT_DIR"
echo ""

# Check if dataset exists
if [ ! -f "$DATASET" ]; then
    echo "Error: Dataset not found: $DATASET"
    echo "Create it with: python scripts/create_eval_datasets.py --type $COMPONENT --output $DATASET"
    exit 1
fi

echo "✓ Dataset found"
echo ""

# Run evaluation in container
echo "Running evaluation..."

SCRIPT_PATH="/app/scripts/run_comprehensive_evaluation.py"
CONTAINER_DATASET="/app/$DATASET"
CONTAINER_OUTPUT="/app/$OUTPUT_DIR"

docker exec -it $CONTAINER_NAME python $SCRIPT_PATH \
    --component $COMPONENT \
    --dataset $CONTAINER_DATASET \
    --output-dir $CONTAINER_OUTPUT \
    --run-id $RUN_ID

if [ $? -eq 0 ]; then
    echo ""
    echo "✓ Evaluation completed successfully!"
    echo ""
    echo "Results saved in container at: $CONTAINER_OUTPUT"
    echo ""
    echo "To copy results to host:"
    echo "  docker cp $CONTAINER_NAME:$CONTAINER_OUTPUT $OUTPUT_DIR"
    echo ""
    echo "Or view in container:"
    echo "  docker exec -it $CONTAINER_NAME ls -la $CONTAINER_OUTPUT"
else
    echo ""
    echo "✗ Evaluation failed"
    exit 1
fi

