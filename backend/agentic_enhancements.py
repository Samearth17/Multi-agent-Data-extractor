"""
Agentic AI Enhancements Module
==============================
This module adds advanced agentic capabilities to the Universal Data Extractor:

1. ReAct Pattern (Reason-Act-Observe)
2. Agent Memory System
3. Confidence Scoring
4. Query Decomposition
5. Inter-Agent Communication

Author: Enhanced for Agentic AI Portfolio Project
"""

import os
import re
import json
import time
import hashlib
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field, asdict
from datetime import datetime
from collections import defaultdict

from backend.db import get_all_tables, get_schema_prompt, engine
from backend.graph import _build_llm, get_available_providers, _parse_markdown_table
from sqlalchemy import text


# ============================================================================
# DATA STRUCTURES FOR AGENTIC SYSTEMS
# ============================================================================

@dataclass
class AgentThought:
    """Represents a single thought in the ReAct cycle"""
    step: int
    thought: str
    action: Optional[str] = None
    action_input: Optional[Dict] = None
    observation: Optional[str] = None
    timestamp: float = field(default_factory=time.time)
    
    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class AgentMemory:
    """Stores conversation history and learned patterns"""
    session_id: str
    queries: List[Dict] = field(default_factory=list)
    insights: List[str] = field(default_factory=list)
    preferences: Dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    
    def add_query(self, question: str, answer: str, metadata: Dict = None):
        self.queries.append({
            "question": question,
            "answer": answer,
            "metadata": metadata or {},
            "timestamp": time.time()
        })
        # Keep only last 10 queries
        if len(self.queries) > 10:
            self.queries = self.queries[-10:]
    
    def add_insight(self, insight: str):
        if insight not in self.insights:
            self.insights.append(insight)
    
    def get_context(self) -> str:
        """Build context from recent queries and insights"""
        if not self.queries:
            return ""
        
        context_parts = ["Previous conversation context:"]
        for q in self.queries[-3:]:  # Last 3 queries
            context_parts.append(f"Q: {q['question']}")
            context_parts.append(f"A: {q['answer'][:200]}...")
        
        if self.insights:
            context_parts.append("\nKey insights discovered:")
            context_parts.extend(f"- {i}" for i in self.insights[-3:])
        
        return "\n".join(context_parts)
    
    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class AgentMessage:
    """Structured message for inter-agent communication"""
    sender_id: str
    receiver_id: Optional[str]  # None = broadcast
    message_type: str  # 'query', 'result', 'delegation', 'insight'
    content: Dict[str, Any]
    confidence: float = 0.0
    timestamp: float = field(default_factory=time.time)
    message_id: str = field(default_factory=lambda: hashlib.md5(
        f"{time.time()}-{os.urandom(8).hex()}").hexdigest()[:12])
    
    def to_dict(self) -> Dict:
        return asdict(self)


class MessageBus:
    """Publish-subscribe message bus for agent communication"""
    
    def __init__(self):
        self.subscribers: Dict[str, List[str]] = defaultdict(list)
        self.message_history: List[AgentMessage] = []
        self.broadcast_queue: List[AgentMessage] = []
    
    def subscribe(self, agent_id: str, topic: str):
        """Subscribe an agent to a topic"""
        if agent_id not in self.subscribers[topic]:
            self.subscribers[topic].append(agent_id)
    
    def publish(self, message: AgentMessage):
        """Publish a message to the bus"""
        self.message_history.append(message)
        if message.receiver_id is None:  # Broadcast
            self.broadcast_queue.append(message)
        # Keep only last 50 messages
        if len(self.message_history) > 50:
            self.message_history = self.message_history[-50:]
    
    def get_messages_for_agent(self, agent_id: str) -> List[AgentMessage]:
        """Get all messages relevant to an agent"""
        relevant = []
        for msg in self.message_history[-20:]:
            if msg.receiver_id == agent_id or msg.receiver_id is None:
                relevant.append(msg)
        return relevant
    
    def clear_old_messages(self, max_age_seconds: int = 300):
        """Clear messages older than max_age_seconds"""
        cutoff = time.time() - max_age_seconds
        self.message_history = [
            m for m in self.message_history 
            if m.timestamp > cutoff
        ]


# Global instances (in production, use proper dependency injection)
_memory_store: Dict[str, AgentMemory] = {}
_message_bus = MessageBus()


def get_agent_memory(session_id: str) -> AgentMemory:
    """Get or create memory for a session"""
    if session_id not in _memory_store:
        _memory_store[session_id] = AgentMemory(session_id=session_id)
    return _memory_store[session_id]


def calculate_confidence(result: Dict, schema_info: str) -> float:
    """
    Calculate confidence score for an agent's result.
    Returns value between 0.0 and 1.0
    """
    confidence = 0.5  # Base confidence
    
    # Factor 1: Has actual data (not empty)
    if result.get('data', {}).get('data'):
        confidence += 0.2
    
    # Factor 2: SQL was successfully executed
    if result.get('sql'):
        confidence += 0.15
    
    # Factor 3: Multiple rows returned
    data_rows = len(result.get('data', {}).get('data', []))
    if data_rows > 0:
        confidence += min(0.15, data_rows * 0.02)
    
    # Factor 4: No error indicators
    if 'error' not in result.get('status', ''):
        confidence += 0.1
    
    # Cap at 0.95 (never claim 100% certainty)
    return min(0.95, confidence)


# ============================================================================
# REACT PATTERN IMPLEMENTATION
# ============================================================================

class ReActAgent:
    """
    Reason-Act-Observe agent implementation.
    
    This agent follows the ReAct pattern:
    1. REASON: Think about what needs to be done
    2. ACT: Execute an action (SQL query, tool call, etc.)
    3. OBSERVE: Analyze the result
    4. REPEAT: Continue until the question is answered
    """
    
    def __init__(self, agent_id: str, llm_provider: str = None):
        self.agent_id = agent_id
        self.llm = _build_llm(llm_provider) if llm_provider else None
        self.max_iterations = 5
        self.thoughts: List[AgentThought] = []
    
    def reason_about_question(self, question: str, schema: str, 
                             context: str = "") -> str:
        """Generate reasoning about how to approach the question"""
        prompt = f"""You are analyzing a data question. Think step-by-step about the best approach.

Question: {question}

{context if context else ''}

Available Tables Schema:
{schema[:2000]}

Task: Outline your strategy for answering this question.
- What tables might be relevant?
- What SQL operations will you need?
- Are there any potential challenges?

Provide your reasoning in 2-3 sentences."""
        
        try:
            response = self.llm.invoke(prompt)
            return response.content if hasattr(response, 'content') else str(response)
        except Exception as e:
            return f"Reasoning step skipped due to: {str(e)[:100]}"
    
    def act_execute_sql(self, sql_query: str) -> Dict:
        """Execute a SQL query and return results"""
        try:
            with engine.connect() as conn:
                result = conn.execute(text(sql_query))
                rows = [dict(r._mapping) for r in result]
            
            return {
                "success": True,
                "data": rows,
                "row_count": len(rows),
                "error": None
            }
        except Exception as e:
            return {
                "success": False,
                "data": [],
                "row_count": 0,
                "error": str(e)
            }
    
    def observe_and_reflect(self, question: str, sql_result: Dict, 
                           previous_thoughts: List[AgentThought]) -> str:
        """Analyze the result and decide next steps"""
        if sql_result.get('success') and sql_result.get('row_count') > 0:
            return f"Query successful! Retrieved {sql_result['row_count']} rows. " \
                   f"This should be sufficient to answer the question."
        elif not sql_result.get('success'):
            return f"Query failed: {sql_result.get('error', 'Unknown error')}. " \
                   f"Need to revise the SQL approach."
        else:
            return "Query returned 0 rows. Need to reconsider the approach or " \
                   "check if data exists in the expected format."
    
    def run_react_cycle(self, question: str, schema: str, 
                       context: str = "") -> Dict:
        """
        Execute full ReAct cycle.
        Returns structured result with thoughts chain.
        """
        self.thoughts = []
        start_time = time.time()
        
        # Initialize LLM if not already done
        if not self.llm:
            self.llm = _build_llm()
        
        current_question = question
        
        for iteration in range(self.max_iterations):
            # STEP 1: REASON
            reasoning = self.reason_about_question(
                current_question, schema, context
            )
            
            thought = AgentThought(
                step=iteration + 1,
                thought=reasoning,
                action="analyze",
                action_input={"question": current_question}
            )
            
            # STEP 2: ACT (Generate and execute SQL)
            sql_prompt = f"""Based on this reasoning: {reasoning}

Generate a SQL query to answer: {current_question}

Schema:
{schema[:2000]}

Return ONLY the SQL query, no explanation."""
            
            try:
                sql_response = self.llm.invoke(sql_prompt)
                sql_query = sql_response.content if hasattr(sql_response, 'content') else str(sql_response)
                # Extract SQL from response
                sql_match = re.search(
                    r'(SELECT|WITH|CREATE|DROP).*?(?:;|$)', 
                    sql_query, 
                    re.DOTALL | re.IGNORECASE
                )
                if sql_match:
                    sql_query = sql_match.group(0).strip().rstrip(';')
                
                thought.action = "sql_query"
                thought.action_input = {"query": sql_query}
                
                # Execute the query
                result = self.act_execute_sql(sql_query)
                thought.observation = (
                    f"Success: {result['success']}, "
                    f"Rows: {result['row_count']}"
                )
                
            except Exception as e:
                result = {"success": False, "error": str(e), "data": []}
                thought.observation = f"Error executing query: {str(e)[:200]}"
            
            self.thoughts.append(thought)
            
            # STEP 3: OBSERVE & REFLECT
            reflection = self.observe_and_reflect(
                question, result, self.thoughts
            )
            
            # Check if we have a good answer
            if result.get('success') and result.get('row_count') > 0:
                # Generate final answer
                answer_prompt = f"""Question: {question}
SQL Results: {json.dumps(result['data'][:5], default=str)}
Reflection: {reflection}

Provide a clear, concise answer with key insights."""
                
                try:
                    final_response = self.llm.invoke(answer_prompt)
                    final_answer = final_response.content if hasattr(final_response, 'content') else str(final_response)
                except:
                    final_answer = f"Results: {json.dumps(result['data'][:10], default=str)}"
                
                return {
                    "status": "success",
                    "answer": final_answer,
                    "data": result['data'],
                    "sql": sql_query if 'sql_query' in thought.action else "",
                    "thoughts": [t.to_dict() for t in self.thoughts],
                    "iterations": iteration + 1,
                    "elapsed_time": time.time() - start_time,
                    "agent_id": self.agent_id
                }
            
            # If failed, try to reformulate
            if not result.get('success'):
                current_question = f"{question} (Alternative approach needed)"
                continue
        
        # Max iterations reached
        return {
            "status": "partial",
            "answer": "Could not complete full analysis within iteration limit.",
            "thoughts": [t.to_dict() for t in self.thoughts],
            "iterations": self.max_iterations,
            "elapsed_time": time.time() - start_time,
            "agent_id": self.agent_id
        }


# ============================================================================
# QUERY DECOMPOSITION
# ============================================================================

def decompose_complex_query(question: str, schema: str) -> List[str]:
    """
    Break down complex questions into simpler sub-questions.
    Uses LLM to identify independent query components.
    """
    llm = _build_llm()
    
    prompt = f"""Analyze this question and break it into 2-4 simpler sub-questions if needed.

Question: {question}

Schema: {schema[:1500]}

If the question is simple, return it as-is.
If complex, decompose into independent sub-questions that can be answered separately.

Format your response as a JSON list of strings.
Example: ["Sub-question 1?", "Sub-question 2?"]

Only return the JSON list, nothing else."""
    
    try:
        response = llm.invoke(prompt)
        content = response.content if hasattr(response, 'content') else str(response)
        
        # Extract JSON from response
        json_match = re.search(r'\[.*\]', content, re.DOTALL)
        if json_match:
            sub_questions = json.loads(json_match.group(0))
            if isinstance(sub_questions, list) and len(sub_questions) > 0:
                return sub_questions
    except Exception as e:
        print(f"Query decomposition failed: {e}")
    
    # Fallback: return original question
    return [question]


def merge_sub_answers(sub_answers: List[Dict], original_question: str) -> str:
    """Combine answers from sub-questions into coherent response"""
    llm = _build_llm()
    
    answers_text = "\n\n".join([
        f"Sub-result {i+1}: {a.get('answer', 'No answer')}"
        for i, a in enumerate(sub_answers)
    ])
    
    prompt = f"""Original Question: {original_question}

Sub-answers:
{answers_text}

Synthesize these sub-answers into a comprehensive, coherent response to the original question.
Highlight key findings and relationships between the sub-results.

Provide your answer in markdown format with clear sections."""
    
    try:
        response = llm.invoke(prompt)
        return response.content if hasattr(response, 'content') else str(response)
    except:
        return answers_text


# ============================================================================
# ENHANCED AGENT RUNNER WITH MEMORY & CONFIDENCE
# ============================================================================

def run_enhanced_agent_query(
    agent_id: str,
    question: str,
    session_id: str = "default",
    focus_tables: List[str] = None,
    use_react: bool = True,
    include_thought_chain: bool = False
) -> Dict:
    """
    Enhanced agent query runner with:
    - Memory/context from previous queries
    - Confidence scoring
    - ReAct pattern option
    - Thought chain logging
    """
    from backend.agents import (
        AGENT_REGISTRY, get_tables_for_agent, 
        _build_agent_prompt, _get_role_prompt
    )
    
    start_time = time.time()
    
    # Validate agent
    if agent_id not in AGENT_REGISTRY:
        return {
            "status": "error",
            "result": {"message": f"Unknown agent: {agent_id}"}
        }
    
    # Get memory context
    memory = get_agent_memory(session_id)
    context = memory.get_context()
    
    # Get schema
    tables = get_tables_for_agent(agent_id)
    if focus_tables:
        tables = [t for t in tables if t in focus_tables]
    
    if not tables:
        return {
            "status": "no_data",
            "result": {"message": "No tables available for this agent"}
        }
    
    schema = get_schema_prompt(tables_list=tables)
    
    # Check if query decomposition is needed
    if len(question) > 100 or '?' in question[50:]:
        sub_questions = decompose_complex_query(question, schema)
        if len(sub_questions) > 1:
            # Run sub-queries
            sub_answers = []
            for sub_q in sub_questions:
                sub_result = run_enhanced_agent_query(
                    agent_id=agent_id,
                    question=sub_q,
                    session_id=session_id,
                    focus_tables=focus_tables,
                    use_react=use_react,
                    include_thought_chain=False
                )
                sub_answers.append(sub_result)
            
            # Merge answers
            merged_answer = merge_sub_answers(sub_answers, question)
            
            final_result = {
                "status": "success",
                "result": {
                    "type": "answer",
                    "answer": merged_answer,
                    "decomposed": True,
                    "sub_questions": sub_questions,
                    "sub_results": sub_answers
                },
                "elapsed": time.time() - start_time
            }
            
            # Store in memory
            memory.add_query(question, merged_answer, {
                "decomposed": True,
                "sub_count": len(sub_questions)
            })
            
            return final_result
    
    # Standard or ReAct execution
    if use_react:
        react_agent = ReActAgent(agent_id=agent_id)
        result = react_agent.run_react_cycle(question, schema, context)
    else:
        # Use existing agent system
        from backend.agents import run_agent_query
        result = run_agent_query(agent_id, question, focus_tables)
    
    # Add confidence score
    if result.get('status') == 'success':
        confidence = calculate_confidence(result.get('result', {}), schema)
        result['confidence'] = confidence
        result['confidence_label'] = (
            "High" if confidence > 0.75 else 
            "Medium" if confidence > 0.5 else "Low"
        )
    
    # Include thought chain if requested
    if include_thought_chain and 'thoughts' in result:
        result['thought_chain'] = result.pop('thoughts')
    elif 'thoughts' in result:
        del result['thoughts']
    
    # Store in memory
    if result.get('status') == 'success':
        answer_text = result.get('result', {}).get('answer', '')[:500]
        memory.add_query(question, answer_text, {
            "agent_id": agent_id,
            "confidence": result.get('confidence', 0.0),
            "elapsed": result.get('elapsed', 0.0)
        })
    
    result['elapsed'] = time.time() - start_time
    result['session_id'] = session_id
    
    return result


# ============================================================================
# INTER-AGENT COMMUNICATION EXAMPLES
# ============================================================================

def agent_broadcast_insight(agent_id: str, insight: str, confidence: float):
    """Broadcast an insight to all agents"""
    message = AgentMessage(
        sender_id=agent_id,
        receiver_id=None,  # Broadcast
        message_type='insight',
        content={"insight": insight},
        confidence=confidence
    )
    _message_bus.publish(message)


def agent_request_delegation(from_agent: str, to_agent: str, task: str):
    """Request another agent to handle a sub-task"""
    message = AgentMessage(
        sender_id=from_agent,
        receiver_id=to_agent,
        message_type='delegation',
        content={"task": task, "requester": from_agent}
    )
    _message_bus.publish(message)
    
    # In a full implementation, wait for response
    return message.message_id


def get_agent_communication_log(agent_id: str) -> List[Dict]:
    """Get recent communication history for an agent"""
    messages = _message_bus.get_messages_for_agent(agent_id)
    return [m.to_dict() for m in messages[-20:]]


# ============================================================================
# METRICS & OBSERVABILITY
# ============================================================================

class AgentMetrics:
    """Track and report agent performance metrics"""
    
    def __init__(self):
        self.query_count = 0
        self.success_count = 0
        self.total_latency = 0.0
        self.confidence_scores: List[float] = []
        self.token_usage = 0
        self.errors: List[str] = []
    
    def record_query(self, result: Dict):
        """Record metrics from a query result"""
        self.query_count += 1
        
        if result.get('status') == 'success':
            self.success_count += 1
        
        if 'elapsed' in result:
            self.total_latency += result['elapsed']
        
        if 'confidence' in result:
            self.confidence_scores.append(result['confidence'])
        
        if result.get('status') == 'error':
            self.errors.append(result.get('result', {}).get('message', 'Unknown'))
    
    def get_summary(self) -> Dict:
        """Get aggregated metrics summary"""
        return {
            "total_queries": self.query_count,
            "success_rate": (
                self.success_count / self.query_count * 100 
                if self.query_count > 0 else 0
            ),
            "avg_latency": (
                self.total_latency / self.query_count 
                if self.query_count > 0 else 0
            ),
            "avg_confidence": (
                sum(self.confidence_scores) / len(self.confidence_scores)
                if self.confidence_scores else 0
            ),
            "error_count": len(self.errors),
            "recent_errors": self.errors[-5:]
        }


# Global metrics tracker
global_metrics = AgentMetrics()


def track_agent_query(result: Dict):
    """Convenience function to track query metrics"""
    global_metrics.record_query(result)
    return result
