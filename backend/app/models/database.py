import aiosqlite
import os
from datetime import datetime
from typing import Optional, List, Dict, Any

DATABASE_PATH = "./data/knowledge.db"


async def init_db():
    """初始化数据库"""
    os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)
    
    async with aiosqlite.connect(DATABASE_PATH) as db:
        # 创建知识库表
        await db.execute("""
            CREATE TABLE IF NOT EXISTS knowledge_bases (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT,
                document_count INTEGER DEFAULT 0,
                status TEXT DEFAULT 'inactive',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        
        # 创建文档表
        await db.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                file_type TEXT NOT NULL,
                size TEXT NOT NULL,
                file_path TEXT NOT NULL,
                knowledge_base_id TEXT NOT NULL,
                status TEXT DEFAULT 'processing',
                progress INTEGER DEFAULT 0,
                uploaded_at TEXT NOT NULL,
                FOREIGN KEY (knowledge_base_id) REFERENCES knowledge_bases (id)
            )
        """)
        
        # 创建系统配置表
        await db.execute("""
            CREATE TABLE IF NOT EXISTS system_config (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)

        # 创建对话表
        await db.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                knowledge_base_id TEXT,
                knowledge_base_name TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        # 创建消息表
        await db.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                sources TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (conversation_id) REFERENCES conversations (id)
            )
        """)

        await db.commit()


async def get_db():
    """获取数据库连接"""
    db = await aiosqlite.connect(DATABASE_PATH)
    db.row_factory = aiosqlite.Row
    try:
        yield db
    finally:
        await db.close()


class KnowledgeBaseDB:
    @staticmethod
    async def create(db: aiosqlite.Connection, kb_id: str, name: str, description: str = None) -> Dict:
        now = datetime.now().isoformat()
        await db.execute(
            "INSERT INTO knowledge_bases (id, name, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (kb_id, name, description, now, now)
        )
        await db.commit()
        return {"id": kb_id, "name": name, "description": description, "document_count": 0, 
                "status": "inactive", "created_at": now, "updated_at": now}

    @staticmethod
    async def get_all(db: aiosqlite.Connection) -> List[Dict]:
        cursor = await db.execute("SELECT * FROM knowledge_bases ORDER BY created_at DESC")
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    async def get_by_id(db: aiosqlite.Connection, kb_id: str) -> Optional[Dict]:
        cursor = await db.execute("SELECT * FROM knowledge_bases WHERE id = ?", (kb_id,))
        row = await cursor.fetchone()
        return dict(row) if row else None

    @staticmethod
    async def update(db: aiosqlite.Connection, kb_id: str, **kwargs) -> bool:
        kwargs["updated_at"] = datetime.now().isoformat()
        set_clause = ", ".join([f"{k} = ?" for k in kwargs.keys()])
        values = list(kwargs.values()) + [kb_id]
        await db.execute(f"UPDATE knowledge_bases SET {set_clause} WHERE id = ?", values)
        await db.commit()
        return True

    @staticmethod
    async def delete(db: aiosqlite.Connection, kb_id: str) -> bool:
        await db.execute("DELETE FROM knowledge_bases WHERE id = ?", (kb_id,))
        await db.commit()
        return True


class DocumentDB:
    @staticmethod
    async def create(db: aiosqlite.Connection, doc_id: str, name: str, file_type: str, 
                     size: str, file_path: str, knowledge_base_id: str) -> Dict:
        now = datetime.now().isoformat()
        await db.execute(
            """INSERT INTO documents (id, name, file_type, size, file_path, knowledge_base_id, uploaded_at) 
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (doc_id, name, file_type, size, file_path, knowledge_base_id, now)
        )
        await db.commit()
        return {"id": doc_id, "name": name, "file_type": file_type, "size": size,
                "knowledge_base_id": knowledge_base_id, "status": "processing", "progress": 0, "uploaded_at": now}

    @staticmethod
    async def get_all(db: aiosqlite.Connection, knowledge_base_id: str = None) -> List[Dict]:
        if knowledge_base_id:
            cursor = await db.execute(
                """SELECT d.*, kb.name as knowledge_base_name FROM documents d 
                   JOIN knowledge_bases kb ON d.knowledge_base_id = kb.id 
                   WHERE d.knowledge_base_id = ? ORDER BY d.uploaded_at DESC""", (knowledge_base_id,))
        else:
            cursor = await db.execute(
                """SELECT d.*, kb.name as knowledge_base_name FROM documents d 
                   JOIN knowledge_bases kb ON d.knowledge_base_id = kb.id ORDER BY d.uploaded_at DESC""")
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    async def update_status(db: aiosqlite.Connection, doc_id: str, status: str, progress: int = 0):
        await db.execute("UPDATE documents SET status = ?, progress = ? WHERE id = ?", (status, progress, doc_id))
        await db.commit()

    @staticmethod
    async def get_by_id(db: aiosqlite.Connection, doc_id: str) -> Optional[Dict]:
        cursor = await db.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
        row = await cursor.fetchone()
        return dict(row) if row else None

    @staticmethod
    async def delete(db: aiosqlite.Connection, doc_id: str) -> Optional[Dict]:
        cursor = await db.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
        row = await cursor.fetchone()
        if row:
            await db.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
            await db.commit()
            return dict(row)
        return None


class ConversationDB:
    @staticmethod
    async def create(db: aiosqlite.Connection, conv_id: str, title: str,
                     knowledge_base_id: str = None, knowledge_base_name: str = None) -> Dict:
        now = datetime.now().isoformat()
        await db.execute(
            """INSERT INTO conversations (id, title, knowledge_base_id, knowledge_base_name, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (conv_id, title, knowledge_base_id, knowledge_base_name, now, now)
        )
        await db.commit()
        return {"id": conv_id, "title": title, "knowledge_base_id": knowledge_base_id,
                "knowledge_base_name": knowledge_base_name, "created_at": now, "updated_at": now}

    @staticmethod
    async def get_all(db: aiosqlite.Connection) -> List[Dict]:
        cursor = await db.execute("SELECT * FROM conversations ORDER BY updated_at DESC")
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    async def get_by_id(db: aiosqlite.Connection, conv_id: str) -> Optional[Dict]:
        cursor = await db.execute("SELECT * FROM conversations WHERE id = ?", (conv_id,))
        row = await cursor.fetchone()
        return dict(row) if row else None

    @staticmethod
    async def update(db: aiosqlite.Connection, conv_id: str, **kwargs) -> bool:
        kwargs["updated_at"] = datetime.now().isoformat()
        set_clause = ", ".join([f"{k} = ?" for k in kwargs.keys()])
        values = list(kwargs.values()) + [conv_id]
        await db.execute(f"UPDATE conversations SET {set_clause} WHERE id = ?", values)
        await db.commit()
        return True

    @staticmethod
    async def delete(db: aiosqlite.Connection, conv_id: str) -> bool:
        await db.execute("DELETE FROM messages WHERE conversation_id = ?", (conv_id,))
        await db.execute("DELETE FROM conversations WHERE id = ?", (conv_id,))
        await db.commit()
        return True


class MessageDB:
    @staticmethod
    async def create(db: aiosqlite.Connection, msg_id: str, conversation_id: str,
                     role: str, content: str, sources: str = None) -> Dict:
        now = datetime.now().isoformat()
        await db.execute(
            """INSERT INTO messages (id, conversation_id, role, content, sources, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (msg_id, conversation_id, role, content, sources, now)
        )
        await db.commit()
        return {"id": msg_id, "conversation_id": conversation_id, "role": role,
                "content": content, "sources": sources, "created_at": now}

    @staticmethod
    async def get_by_conversation(db: aiosqlite.Connection, conversation_id: str) -> List[Dict]:
        cursor = await db.execute(
            "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
            (conversation_id,)
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

