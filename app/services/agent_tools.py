"""
Agent Tools — Functions callable by the Gemini agent.

The agent has access to:
1. The vector knowledge base (via RAG Service) — for compliance frameworks
2. The relational database — for live care data (branches, employees, incidents)
"""

import datetime
from typing import Optional
from sqlmodel import Session, select
from app.db.session import engine
from app.models.care import Employee, Shift, QCIncident, Client, CarePlan, Branch, Company
from app.models.document import DocumentSource
from app.models.enums import IncidentSeverity, IncidentStatus, DocumentStatus
from app.core.logging import get_logger

logger = get_logger(__name__)


def get_current_time() -> str:
    """Returns the current date and time on the server."""
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def list_branches() -> str:
    """Lists all branches currently operating in the system."""
    logger.info("tool_call", tool="list_branches")
    with Session(engine) as session:
        branches = session.exec(select(Branch)).all()
        if not branches:
            return "No branches found in the system."

        resp = "Branches operating:\n"
        for b in branches:
            resp += f"- {b.name} ({b.location}) - Service: {b.service_type} - Status: {b.status}\n"
        return resp


def list_branch_members(branch_name: str) -> str:
    """Lists all employees assigned to a specific branch."""
    logger.info("tool_call", tool="list_branch_members", branch=branch_name)
    with Session(engine) as session:
        branch = session.exec(select(Branch).where(Branch.name.ilike(f"%{branch_name}%"))).first()
        if not branch:
            return f"Branch '{branch_name}' not found."

        employees = session.exec(select(Employee).where(Employee.branch_id == branch.id)).all()
        if not employees:
            return f"No employees found for {branch.name}."

        resp = f"Employees at {branch.name}:\n"
        for e in employees:
            resp += f"- {e.first_name} {e.last_name} ({e.role}) - Email: {e.email}\n"
        return resp


def get_employee_profile(email: str) -> str:
    """Retrieves full profile details for an employee by their email."""
    logger.info("tool_call", tool="get_employee_profile", email=email)
    with Session(engine) as session:
        employee = session.exec(select(Employee).where(Employee.email == email)).first()
        if not employee:
            return f"Employee with email {email} not found."

        branch = session.exec(select(Branch).where(Branch.id == employee.branch_id)).first()
        branch_name = branch.name if branch else "Unknown"

        profile = f"Employee Profile for {employee.first_name} {employee.last_name}:\n"
        profile += f"- Role: {employee.role}\n"
        profile += f"- Branch: {branch_name}\n"
        profile += f"- Email: {employee.email}\n"
        return profile


def get_rota(employee_email: str) -> str:
    """Fetches the upcoming shifts for a specific employee by their email."""
    logger.info("tool_call", tool="get_rota", email=employee_email)
    with Session(engine) as session:
        employee = session.exec(select(Employee).where(Employee.email == employee_email)).first()
        if not employee:
            return f"Employee with email {employee_email} not found."

        shifts = session.exec(
            select(Shift).where(Shift.employee_id == employee.id).order_by(Shift.start_time)
        ).all()

        if not shifts:
            return f"No scheduled shifts found for {employee.first_name} {employee.last_name}."

        rota_info = f"Rota for {employee.first_name} {employee.last_name}:\n"
        for shift in shifts:
            rota_info += f"- {shift.start_time.strftime('%Y-%m-%d %H:%M')} to {shift.end_time.strftime('%H:%M')} ({shift.status})\n"
        return rota_info


def list_clients(branch_name: str) -> str:
    """Lists all active clients assigned to a specific branch."""
    logger.info("tool_call", tool="list_clients", branch=branch_name)
    with Session(engine) as session:
        branch = session.exec(select(Branch).where(Branch.name.ilike(f"%{branch_name}%"))).first()
        if not branch:
            return f"Branch '{branch_name}' not found."

        clients = session.exec(select(Client).where(Client.branch_id == branch.id)).all()
        if not clients:
            return f"No clients found for {branch.name}."

        resp = f"Active Clients at {branch.name}:\n"
        for c in clients:
            resp += f"- {c.first_name} {c.last_name} (Status: {c.status})\n"
        return resp


def get_compliance_status(branch_name: str) -> str:
    """Summarizes the current incidents and compliance status for a branch."""
    logger.info("tool_call", tool="get_compliance_status", branch=branch_name)
    with Session(engine) as session:
        branch = session.exec(select(Branch).where(Branch.name.ilike(f"%{branch_name}%"))).first()
        if not branch:
            return f"Branch '{branch_name}' not found."

        incidents = session.exec(
            select(QCIncident).where(QCIncident.branch_id == branch.id)
        ).all()

        if not incidents:
            return f"Branch {branch.name} is fully compliant. No open incidents."

        open_count = sum(1 for i in incidents if i.status != IncidentStatus.RESOLVED)
        critical_count = sum(1 for i in incidents if i.severity in [IncidentSeverity.HIGH, IncidentSeverity.CRITICAL])

        status = f"Compliance Status for {branch.name}:\n"
        status += f"Total Incidents: {len(incidents)} | Open: {open_count} | High/Critical: {critical_count}\n"
        for inc in incidents:
            status += f"- [{inc.id}] [{inc.severity}] {inc.title}: {inc.status}\n"
        return status


def create_incident(branch_name: str, title: str, description: str, severity: str = "Medium") -> str:
    """Creates a new quality/compliance incident report."""
    logger.info("tool_call", tool="create_incident", branch=branch_name, title=title)
    with Session(engine) as session:
        branch = session.exec(select(Branch).where(Branch.name.ilike(f"%{branch_name}%"))).first()
        if not branch:
            return f"Branch '{branch_name}' not found."

        try:
            sev_enum = IncidentSeverity(severity.capitalize())
        except ValueError:
            sev_enum = IncidentSeverity.MEDIUM

        incident = QCIncident(
            branch_id=branch.id,
            title=title,
            description=description,
            severity=sev_enum
        )
        session.add(incident)
        session.commit()
        return f"Incident '{title}' reported successfully for {branch.name}. ID: {incident.id}"


def generate_compliance_report(branch_name: str) -> str:
    """Generates a detailed compliance summary report for a branch."""
    logger.info("tool_call", tool="generate_compliance_report", branch=branch_name)
    summary = get_compliance_status(branch_name)
    report = f"--- COMPLIANCE REPORT: {branch_name.upper()} ---\n"
    report += f"Generated on: {get_current_time()}\n"
    report += summary
    report += "\nAssessment: Action required if incidents are High/Critical severity."
    return report


def create_rota_shift(email: str, start_time: str, end_time: str) -> str:
    """Creates a new shift for an employee. Times should be in YYYY-MM-DD HH:MM:SS format."""
    logger.info("tool_call", tool="create_rota_shift", email=email)
    with Session(engine) as session:
        employee = session.exec(select(Employee).where(Employee.email == email)).first()
        if not employee:
            return f"Employee with email {email} not found."

        try:
            start_dt = datetime.datetime.strptime(start_time, "%Y-%m-%d %H:%M:%S")
            end_dt = datetime.datetime.strptime(end_time, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return "Invalid time format. Use YYYY-MM-DD HH:MM:SS."

        shift = Shift(employee_id=employee.id, start_time=start_dt, end_time=end_dt)
        session.add(shift)
        session.commit()
        return f"Shift created successfully for {employee.first_name} {employee.last_name}."


def resolve_incident(incident_id: int) -> str:
    """Marks a QC Incident as RESOLVED."""
    logger.info("tool_call", tool="resolve_incident", incident_id=incident_id)
    with Session(engine) as session:
        incident = session.exec(select(QCIncident).where(QCIncident.id == incident_id)).first()
        if not incident:
            return f"Incident with ID {incident_id} not found."
        
        incident.status = IncidentStatus.RESOLVED
        session.add(incident)
        session.commit()
        return f"Incident {incident_id} successfully marked as RESOLVED."


def get_client_care_plan(client_name: str) -> str:
    """Fetches the active care plan for a specified client by name."""
    logger.info("tool_call", tool="get_client_care_plan", client=client_name)
    with Session(engine) as session:
        clients = session.exec(select(Client).where(Client.first_name.ilike(f"%{client_name}%") | Client.last_name.ilike(f"%{client_name}%"))).all()
        if not clients:
            return f"Client '{client_name}' not found."
            
        client = clients[0]
        care_plan = session.exec(select(CarePlan).where(CarePlan.client_id == client.id)).first()
        if not care_plan:
            return f"No care plan found for {client.first_name} {client.last_name}."
            
        return f"Care Plan for {client.first_name} {client.last_name}:\nTITLE: {care_plan.title}\nCONTENT: {care_plan.content}"


def update_care_plan(client_name: str, updates: str) -> str:
    """Appends updates or notes to a client's existing care plan."""
    logger.info("tool_call", tool="update_care_plan", client=client_name)
    with Session(engine) as session:
        clients = session.exec(select(Client).where(Client.first_name.ilike(f"%{client_name}%") | Client.last_name.ilike(f"%{client_name}%"))).all()
        if not clients:
            return f"Client '{client_name}' not found."
            
        client = clients[0]
        care_plan = session.exec(select(CarePlan).where(CarePlan.client_id == client.id)).first()
        if not care_plan:
            return f"No care plan found for {client.first_name} {client.last_name}. Cannot update."
            
        care_plan.content += f"\n[AI-ADDED UPDATE {get_current_time()}]: {updates}"
        session.add(care_plan)
        session.commit()
        return f"Care plan updated securely for {client.first_name} {client.last_name}."


def list_ingested_frameworks() -> str:
    """Returns a list of all regulatory documents currently vectorized in the knowledge base."""
    logger.info("tool_call", tool="list_ingested_frameworks")
    with Session(engine) as session:
        docs = session.exec(select(DocumentSource).where(DocumentSource.status == DocumentStatus.ACTIVE)).all()
        if not docs:
            return "No regulatory frameworks or care protocols currently ingested in the AI brain."
            
        resp = "Ingested Regulatory Frameworks (Vectorized):\n"
        for d in docs:
            resp += f"- {d.filename} (Version {d.version}) - Processed at {d.created_at.strftime('%Y-%m-%d')}\n"
        return resp


def escalate_incident(incident_id: int) -> str:
    """Escalates an incident to CRITICAL severity and marks it as OPEN."""
    logger.info("tool_call", tool="escalate_incident", incident_id=incident_id)
    with Session(engine) as session:
        incident = session.exec(select(QCIncident).where(QCIncident.id == incident_id)).first()
        if not incident:
            return f"Incident with ID {incident_id} not found."
        
        incident.severity = IncidentSeverity.CRITICAL
        incident.status = IncidentStatus.OPEN
        session.add(incident)
        session.commit()
        return f"Incident {incident_id} has been ESCALATED to CRITICAL severity."


def search_employees_by_role(role_name: str) -> str:
    """Searches for all employees across all branches matching a specific role (e.g., 'Registered Nurse', 'Manager')."""
    logger.info("tool_call", tool="search_employees_by_role", role=role_name)
    with Session(engine) as session:
        employees = session.exec(select(Employee).where(Employee.role.ilike(f"%{role_name}%"))).all()
        if not employees:
            return f"No employees found with role containing '{role_name}'."
            
        resp = f"Employees with role '{role_name}':\n"
        for e in employees:
            branch = session.exec(select(Branch).where(Branch.id == e.branch_id)).first()
            branch_name = branch.name if branch else "Unknown Branch"
            resp += f"- {e.first_name} {e.last_name} ({e.email}) at {branch_name}\n"
        return resp
