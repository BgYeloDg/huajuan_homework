import asyncio
import uuid
from typing import Dict, List, Optional, Callable
from datetime import datetime
from enum import Enum

class TaskStatus(Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class TaskInfo:
    def __init__(self, task_id: str, content: str, subject: str = None):
        self.task_id = task_id
        self.content = content
        self.subject = subject
        self.status = TaskStatus.PENDING
        self.progress = 0
        self.current_step = ""
        self.created_at = datetime.now()
        self.started_at = None
        self.completed_at = None
        self.result = None
        self.error = None
        self.estimated_time = 0
        self.rag_results_count = 0
        self.rag_used = False

class TaskQueue:
    def __init__(self, max_concurrent: int = 3):
        self.max_concurrent = max_concurrent
        self.tasks: Dict[str, TaskInfo] = {}
        self.pending_queue: List[str] = []
        self.processing_count = 0
        self.lock = asyncio.Lock()
    
    def add_task(self, content: str, subject: str = None) -> str:
        task_id = str(uuid.uuid4())[:8]
        task = TaskInfo(task_id, content, subject)
        self.tasks[task_id] = task
        self.pending_queue.append(task_id)
        return task_id
    
    def get_task(self, task_id: str) -> Optional[TaskInfo]:
        return self.tasks.get(task_id)
    
    def get_processing_tasks(self) -> List[TaskInfo]:
        return [t for t in self.tasks.values() if t.status == TaskStatus.PROCESSING]
    
    def get_pending_tasks(self) -> List[TaskInfo]:
        return [t for t in self.tasks.values() if t.status == TaskStatus.PENDING]
    
    def get_recent_tasks(self, limit: int = 5) -> List[TaskInfo]:
        return sorted(
            [t for t in self.tasks.values() if t.status in [TaskStatus.COMPLETED, TaskStatus.FAILED]],
            key=lambda x: x.completed_at or x.created_at,
            reverse=True
        )[:limit]
    
    async def update_task_progress(self, task_id: str, progress: int, step: str):
        async with self.lock:
            if task_id in self.tasks:
                self.tasks[task_id].progress = progress
                self.tasks[task_id].current_step = step
    
    async def update_rag_info(self, task_id: str, rag_results_count: int, rag_used: bool):
        async with self.lock:
            if task_id in self.tasks:
                self.tasks[task_id].rag_results_count = rag_results_count
                self.tasks[task_id].rag_used = rag_used
    
    async def start_task(self, task_id: str):
        async with self.lock:
            if task_id in self.tasks and self.tasks[task_id].status == TaskStatus.PENDING:
                self.tasks[task_id].status = TaskStatus.PROCESSING
                self.tasks[task_id].started_at = datetime.now()
                self.processing_count += 1
                if task_id in self.pending_queue:
                    self.pending_queue.remove(task_id)
    
    async def complete_task(self, task_id: str, result: dict = None):
        async with self.lock:
            if task_id in self.tasks:
                self.tasks[task_id].status = TaskStatus.COMPLETED
                self.tasks[task_id].completed_at = datetime.now()
                self.tasks[task_id].result = result
                self.tasks[task_id].progress = 100
                self.processing_count = max(0, self.processing_count - 1)
    
    async def fail_task(self, task_id: str, error: str):
        async with self.lock:
            if task_id in self.tasks:
                self.tasks[task_id].status = TaskStatus.FAILED
                self.tasks[task_id].completed_at = datetime.now()
                self.tasks[task_id].error = error
                self.processing_count = max(0, self.processing_count - 1)
    
    async def can_process(self) -> bool:
        async with self.lock:
            return self.processing_count < self.max_concurrent
    
    async def get_next_pending(self) -> Optional[str]:
        async with self.lock:
            if self.pending_queue and self.processing_count < self.max_concurrent:
                return self.pending_queue[0]
            return None

task_queue = TaskQueue(max_concurrent=1)