"""
Agent Service —  Gemini-powered agentic chat interface.

Has access to:
1. RAG Service (query_knowledge_base) — searches the vector DB for compliance frameworks
2. Agent Tools — queries live care data (branches, employees, incidents)

This is the "brain" that decides whether to search the knowledge base,
query operational data, or answer from its own knowledge.
"""

import google.generativeai as genai
from app.core.config import settings
from app.services.rag_service import RAGService
from app.services import agent_tools
from app.db.repositories.chat_repo import ChatRepository
from app.core.logging import get_logger
from typing import Optional
from google.api_core import exceptions as google_exceptions
from fastapi import HTTPException

logger = get_logger(__name__)


class AgentService:
    def __init__(self, rag_service: RAGService, chat_repo: ChatRepository = None):
        self.rag = rag_service
        self.chat_repo = chat_repo
        genai.configure(api_key=settings.GOOGLE_API_KEY)

        # Define tools accessible to the agent
        self.tools = [
            self.query_knowledge_base,
            agent_tools.get_current_time,
            agent_tools.list_branches,
            agent_tools.list_branch_members,
            agent_tools.get_employee_profile,
            agent_tools.get_rota,
            agent_tools.list_clients,
            agent_tools.get_compliance_status,
            agent_tools.create_incident,
            agent_tools.generate_compliance_report,
            agent_tools.create_rota_shift,
            agent_tools.resolve_incident,
            agent_tools.get_client_care_plan,
            agent_tools.update_care_plan,
            agent_tools.list_ingested_frameworks,
        ]

        self.model = genai.GenerativeModel(
            model_name="models/gemini-flash-latest",
            tools=self.tools,
            system_instruction=(
                "You are CareWise AI AI, a healthcare compliance and management assistant. "
                "You have access to: (1) a knowledge base of uploaded compliance frameworks, "
                "clinical guidelines, and care protocols; (2) live operational data including "
                "branches, employees, clients, care plans, shifts, and quality incidents. "
                "When asked about compliance or regulatory requirements, ALWAYS search the "
                "knowledge base first using query_knowledge_base. When asked about specific "
                "branches, employees, clients (and their care plans), or incidents, use the appropriate data tools. "
                "You can deeply examine care plans, update them, list ingested frameworks to see what is loaded, "
                "or resolve incidents. You can cross-reference both sources to generate compliance readiness assessments."
            )
        )

    def query_knowledge_base(self, query: str) -> str:
        """
        Searches the uploaded compliance frameworks, clinical guidelines,
        and care protocols in the vector knowledge base.
        Use this to find regulatory requirements, best practices, and standards.
        """
        logger.info("rag_query", query=query)
        import asyncio
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(asyncio.run, self.rag.retrieve_context(query))
            result = future.result()
            if not result:
                return "No relevant information found in the knowledge base for this query."
            return result

    def _build_history_from_messages(self, messages) -> list:
        """Converts ChatMessage objects into Gemini-compatible history format."""
        history = []
        for msg in messages:
            history.append({
                "role": msg.role,
                "parts": [msg.content]
            })
        return history

    async def chat(
        self,
        user_message: str,
        session_id: Optional[str] = None,
        history: list = None,
        model_name: Optional[str] = None
    ) -> tuple:
        """
        Starts an agentic chat session.
        Returns (response_text, session_id).
        """
        logger.info("agent_chat_start", session_id=session_id)

        # Session management
        if session_id and self.chat_repo:
            session = self.chat_repo.get_session(session_id)
            if not session:
                session = self.chat_repo.create_session()
                session_id = session.id

            messages = self.chat_repo.get_messages(session_id, limit=30)
            history = self._build_history_from_messages(messages)
            self.chat_repo.add_message(session_id, "user", user_message)

        elif not session_id and self.chat_repo:
            session = self.chat_repo.create_session()
            session_id = session.id
            self.chat_repo.add_message(session_id, "user", user_message)
            history = []

        try:
            model_to_use = (
                genai.GenerativeModel(model_name=model_name, tools=self.tools)
                if model_name else self.model
            )
            chat_session = model_to_use.start_chat(
                history=history or [],
                enable_automatic_function_calling=True
            )
            response = await chat_session.send_message_async(user_message)
            response_text = response.text

            logger.info("agent_response_success", session_id=session_id)
        except google_exceptions.ResourceExhausted:
            logger.warning("agent_chat_rate_limit", session_id=session_id)
            raise HTTPException(status_code=429, detail="Rate limit exceeded. Please try again later.")
        except Exception as e:
            logger.error("agent_chat_error", session_id=session_id, error=str(e), exc_info=True)
            response_text = "I'm sorry, I encountered an error processing your request. Please try again."

        # Save model response
        if session_id and self.chat_repo:
            self.chat_repo.add_message(session_id, "model", response_text)

        return response_text, session_id
