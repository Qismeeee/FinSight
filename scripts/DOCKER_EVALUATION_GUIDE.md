# Docker Evaluation Guide

## ✅ Đã setup

1. ✓ Docker scripts để chạy evaluation trong container
2. ✓ Docker-compose đã mount `data/` và `results/` vào container
3. ✓ Container `fin-ed-service` đang chạy

## 🚀 Cách sử dụng

### Bước 1: Restart container để mount volumes mới (nếu cần)

```powershell
docker-compose restart fin-ed
```

Hoặc nếu chưa có volumes:
```powershell
docker-compose up -d fin-ed
```

### Bước 2: Chạy RAG Evaluation

**PowerShell:**
```powershell
.\scripts\run_evaluation_docker.ps1 -Component rag
```

**Bash:**
```bash
bash scripts/run_evaluation_docker.sh rag
```

**Với custom dataset:**
```powershell
.\scripts\run_evaluation_docker.ps1 -Component rag -Dataset data/eval/rag_test.jsonl -RunId eval_rag_custom
```

### Bước 3: Chạy Text2SQL Evaluation

```powershell
.\scripts\run_evaluation_docker.ps1 -Component text2sql
```

### Bước 4: Copy Results về Host

```powershell
.\scripts\copy_evaluation_results.ps1
```

Hoặc manual:
```powershell
docker cp fin-ed-service:/app/results/evaluation results/evaluation
```

### Bước 5: Generate Chapter 5 Report

```powershell
docker exec -it fin-ed-service python scripts/generate_chapter5_report.py --results-dir results/evaluation --output-dir results/evaluation
```

## 📋 Scripts Available

1. **run_evaluation_docker.ps1** - Chạy evaluation trong container (PowerShell)
2. **run_evaluation_docker.sh** - Chạy evaluation trong container (Bash)
3. **copy_evaluation_results.ps1** - Copy results từ container về host

## 🔍 Kiểm tra

### Kiểm tra datasets trong container:
```powershell
docker exec -it fin-ed-service ls -la /app/data/eval/
```

### Kiểm tra results trong container:
```powershell
docker exec -it fin-ed-service ls -la /app/results/evaluation/
```

### Xem logs:
```powershell
docker logs fin-ed-service -f
```

## ⚠️ Troubleshooting

### Lỗi: Container not running
```powershell
docker-compose up -d fin-ed
```

### Lỗi: Dataset not found
- Kiểm tra datasets đã được mount: `docker exec -it fin-ed-service ls /app/data/eval/`
- Nếu không có, restart container: `docker-compose restart fin-ed`

### Lỗi: Permission denied
- Kiểm tra volumes mount trong docker-compose.yml
- Đảm bảo `./data` và `./results` tồn tại trên host

### Lỗi: DATABASE_URL not found
- Container đã có env vars từ .env file
- Kiểm tra: `docker exec -it fin-ed-service env | grep DATABASE_URL`

## 📊 Output Locations

- **In Container**: `/app/results/evaluation/`
- **On Host**: `results/evaluation/` (sau khi copy)

Files:
- `report_{run_id}.json` - JSON results
- `report_{run_id}.md` - Markdown report  
- `raw_outputs_{run_id}.jsonl` - Raw predictions
- `chapter5_evaluation_report.md` - Full Chapter 5 report

