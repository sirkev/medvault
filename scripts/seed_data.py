"""
Seed Data — Populates test healthcare data.
"""

import asyncio
import random
from datetime import datetime, timedelta
from sqlmodel import Session, select
from app.db.session import engine
from app.models.care import (
    Company, Branch, Employee, Client, CarePlan,
    Shift, QCIncident
)
from app.models.enums import (
    BranchStatus, ClientStatus, ShiftStatus,
    IncidentSeverity, IncidentStatus
)


async def seed_data():
    with Session(engine) as session:
        # Check if already seeded
        existing = session.exec(select(Company)).first()
        if existing:
            # Let's clean out the old seed to inject the rich one
            session.exec(QCIncident.__table__.delete())
            session.exec(Shift.__table__.delete())
            session.exec(CarePlan.__table__.delete())
            session.exec(Client.__table__.delete())
            session.exec(Employee.__table__.delete())
            session.exec(Branch.__table__.delete())
            session.exec(Company.__table__.delete())
            session.commit()

        # 1. Create Company
        company = Company(
            name="CareWise Solutions",
            email="admin@carewise.co.uk",
            phone="+44 20 7123 4567"
        )
        session.add(company)
        session.commit()
        session.refresh(company)

        # 2. Create Branches
        branches_data = [
            ("London Central Branch", "London, SW1A 1AA", "Domiciliary Care"),
            ("Manchester North Branch", "Manchester, M1 1AF", "Residential Care"),
            ("Birmingham Wellness Center", "Birmingham, B1 1AA", "Dementia Specialist"),
            ("Leeds Coastal Care", "Leeds, LS1 1UR", "Supported Living"),
            ("Bristol Care Hub", "Bristol, BS1 5TR", "Palliative Care"),
        ]
        
        branches = []
        for name, loc, stype in branches_data:
            branch = Branch(
                company_id=company.id,
                name=name,
                location=loc,
                service_type=stype,
                status=BranchStatus.OPERATING
            )
            session.add(branch)
            branches.append(branch)
        session.commit()
        for b in branches: session.refresh(b)

        # 3. Create Employees (15)
        employees_data = [
            ("Sarah", "Johnson", "Branch Manager", branches[0]),
            ("Michael", "Smith", "Senior Carer", branches[0]),
            ("David", "O'Connor", "Care Worker", branches[0]),
            ("Emma", "Davis", "Care Coordinator", branches[1]),
            ("James", "Wilson", "Care Worker", branches[1]),
            ("Sophie", "Evans", "Registered Nurse", branches[1]),
            ("Oliver", "Brown", "Branch Manager", branches[2]),
            ("Chloe", "Taylor", "Senior Carer", branches[2]),
            ("Daniel", "Davies", "Care Worker", branches[2]),
            ("Amelia", "Thomas", "Branch Manager", branches[3]),
            ("Harry", "Roberts", "Care Coordinator", branches[3]),
            ("Emily", "White", "Support Worker", branches[3]),
            ("George", "Harris", "Branch Manager", branches[4]),
            ("Mia", "Martin", "Palliative Nurse", branches[4]),
            ("Noah", "Thompson", "Care Worker", branches[4]),
        ]
        
        employees = []
        for fn, ln, role, branch in employees_data:
            emp = Employee(
                branch_id=branch.id,
                first_name=fn,
                last_name=ln,
                email=f"{fn.lower()}.{ln.lower()[0]}@carewise.co.uk",
                role=role
            )
            session.add(emp)
            employees.append(emp)
        session.commit()
        for e in employees: session.refresh(e)

        # 4. Create Clients (10)
        clients_data = [
            ("Robert", "Brown", branches[0]),
            ("Alice", "Wilson", branches[0]),
            ("Dorothy", "Clark", branches[1]),
            ("Arthur", "Pendleton", branches[1]),
            ("Margaret", "Thatcher", branches[2]),
            ("Winston", "Churchill", branches[2]),
            ("Agatha", "Christie", branches[3]),
            ("Florence", "Nightingale", branches[3]),
            ("Charles", "Darwin", branches[4]),
            ("Mary", "Seacole", branches[4]),
        ]
        
        clients = []
        for fn, ln, branch in clients_data:
            cli = Client(
                branch_id=branch.id,
                first_name=fn,
                last_name=ln,
                status=ClientStatus.ACTIVE
            )
            session.add(cli)
            clients.append(cli)
        session.commit()
        for c in clients: session.refresh(c)

        # 5. Create Care Plans (10)
        care_plans_data = [
            (clients[0], "Standard Personal Care Plan", "Morning routine (washing/dressing). Meal prep. Mobility frame."),
            (clients[1], "Diabetes Management Plan", "Insulin at 8 AM and 6 PM. Blood glucose monitoring. Diabetic diet."),
            (clients[2], "Dementia Support Care Plan", "24-hr supervision. Cognitive activities. Fall prevention mapping."),
            (clients[3], "Post-Operative Rehab Plan", "Physio exercises 3x daily. Wound dressing changes every 48 hrs."),
            (clients[4], "Advanced Dementia Care", "Wandering prevention. Finger foods. Soft lighting. Validation therapy."),
            (clients[5], "Stroke Recovery Plan", "Speech therapy exercises. Right-side weakness support. Thickened fluids."),
            (clients[6], "Supported Living Plan", "Weekly shopping support. Budgeting assistance. Social outing escorts."),
            (clients[7], "Mental Health Recovery Plan", "Medication prompting. Anxiety management techniques. Check-ins."),
            (clients[8], "End of Life / Palliative Care", "Pain management (Morphine PRN). Comfort measures. Spiritual support."),
            (clients[9], "Complex Needs Plan", "PEG feeding 4x daily. Hoist transfers only (2 staff). Pressure area care."),
        ]
        
        for cli, title, content in care_plans_data:
            cp = CarePlan(client_id=cli.id, title=title, content=content)
            session.add(cp)

        # 6. Create Shifts (Randomized upcoming)
        now = datetime.utcnow()
        for emp in employees:
            for i in range(3):
                start = now + timedelta(days=i, hours=random.randint(6, 14))
                end = start + timedelta(hours=8)
                shift = Shift(
                    employee_id=emp.id,
                    start_time=start,
                    end_time=end,
                    status=ShiftStatus.SCHEDULED
                )
                session.add(shift)

        # 7. Create QC Incidents (10 across branches)
        incidents_data = [
            (branches[0], "Medication Discrepancy", "Missed evening dose for Robert Brown.", IncidentSeverity.MEDIUM, IncidentStatus.OPEN),
            (branches[0], "Late Visit", "Carer 45 mins late. Client Alice Wilson left unattended.", IncidentSeverity.LOW, IncidentStatus.RESOLVED),
            (branches[1], "Unwitnessed Fall", "Dorothy Clark found on floor. Bruised arm.", IncidentSeverity.HIGH, IncidentStatus.UNDER_INVESTIGATION),
            (branches[1], "Staff Shortage", "Night shift ran with minimum staffing levels.", IncidentSeverity.MEDIUM, IncidentStatus.OPEN),
            (branches[2], "Aggressive Behavior", "Client Margaret struck Care Worker Daniel during personal care.", IncidentSeverity.HIGH, IncidentStatus.UNDER_INVESTIGATION),
            (branches[2], "Wandering Incident", "Client Winston found out of bounds. Boundary alarms failed.", IncidentSeverity.CRITICAL, IncidentStatus.OPEN),
            (branches[3], "Equipment Failure", "Hoist failed during transfer. No injury.", IncidentSeverity.HIGH, IncidentStatus.RESOLVED),
            (branches[3], "Missed Medication", "Agatha Christie refused morning meds. Protocol followed.", IncidentSeverity.LOW, IncidentStatus.CLOSED),
            (branches[4], "Pressure Sore Developed", "Grade 2 pressure sore found on Charles Darwin's heel.", IncidentSeverity.CRITICAL, IncidentStatus.UNDER_INVESTIGATION),
            (branches[4], "Family Complaint", "Family of Mary Seacole complained about cold meals.", IncidentSeverity.LOW, IncidentStatus.OPEN),
        ]
        
        for br, title, desc, sev, stat in incidents_data:
            inc = QCIncident(
                branch_id=br.id,
                title=title,
                description=desc,
                severity=sev,
                status=stat
            )
            session.add(inc)

        session.commit()
        print("Successfully seeded CareWise AI with RICH CareWise Solutions test data!")

if __name__ == "__main__":
    asyncio.run(seed_data())
