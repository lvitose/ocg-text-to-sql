"""
HR & Operations generators: employees, warehouse_shifts.
"""

import random
import uuid
from datetime import date, timedelta, datetime

import pandas as pd
from faker import Faker


_faker = Faker(['de_CH', 'fr_CH', 'it_CH'])  # Swiss locales

# Salary ranges by role (CHF, annual, 2024-2025 Swiss benchmarks)
ROLE_SALARIES = {
    'warehouse_picker':        (52000, 62000),
    'warehouse_packer':        (52000, 62000),
    'warehouse_loader':        (52000, 64000),
    'warehouse_supervisor':    (75000, 95000),
    'customer_support_agent':  (58000, 72000),
    'customer_support_lead':   (85000, 105000),
    'sales_rep':               (65000, 90000),
    'account_manager':         (85000, 120000),
    'engineer':                (95000, 150000),
    'data_analyst':            (85000, 115000),
    'finance_analyst':         (85000, 115000),
    'hr_specialist':           (75000, 100000),
    'marketing_manager':       (95000, 135000),
    'executive':               (160000, 320000),
}

ROLE_TO_DEPT = {
    'warehouse_picker': 'operations',
    'warehouse_packer': 'operations',
    'warehouse_loader': 'operations',
    'warehouse_supervisor': 'operations',
    'customer_support_agent': 'customer_service',
    'customer_support_lead': 'customer_service',
    'sales_rep': 'sales',
    'account_manager': 'sales',
    'engineer': 'engineering',
    'data_analyst': 'engineering',
    'finance_analyst': 'finance',
    'hr_specialist': 'hr',
    'marketing_manager': 'marketing',
    'executive': 'management',
}

WAREHOUSE_LOCATIONS = ['WH-ZURICH', 'WH-BERN', 'WH-BASEL']
EMPLOYMENT_TYPES_WAREHOUSE = ['full_time', 'full_time', 'full_time', 'part_time', 'contractor']
EMPLOYMENT_TYPES_CORP = ['full_time', 'full_time', 'full_time', 'full_time', 'part_time', 'contractor']


def generate_employees(n_total=140):
    """Generate ~140 employees across all roles and warehouses.

    Composition roughly:
      - 70 warehouse workers (50% of total) split across 3 warehouses
      - 20 customer support (14%)
      - 12 sales/account mgmt (9%)
      - 12 engineering (9%)
      - 8 finance (6%)
      - 4 HR (3%)
      - 6 marketing (4%)
      - 8 management/execs (6%)
    """
    employees = []

    # Step 1: executives (top of hierarchy)
    for i in range(3):
        emp_id = f"EMP-{len(employees) + 1:05d}"
        employees.append(_create_employee(emp_id, 'executive', None, 'HQ-ZURICH', hire_offset_days=random.randint(1500, 3500)))

    exec_ids = [e['employee_id'] for e in employees]

    # Step 2: managers (report to execs)
    manager_roles = ['warehouse_supervisor', 'customer_support_lead', 'marketing_manager', 'hr_specialist', 'executive']
    for role in manager_roles:
        for _ in range(random.randint(1, 3)):
            emp_id = f"EMP-{len(employees) + 1:05d}"
            manager = random.choice(exec_ids)
            location = random.choice(WAREHOUSE_LOCATIONS) if role == 'warehouse_supervisor' else 'HQ-ZURICH'
            employees.append(_create_employee(emp_id, role, manager, location, hire_offset_days=random.randint(800, 2500)))

    mgr_ids = [e['employee_id'] for e in employees if e['role'] in ('warehouse_supervisor', 'customer_support_lead')]

    # Step 3: warehouse workers (60-70 people across 3 WHs)
    for warehouse in WAREHOUSE_LOCATIONS:
        n_workers_here = random.randint(20, 26)
        # Find warehouse supervisor for this location
        wh_supervisor = next(
            (e['employee_id'] for e in employees if e.get('primary_location') == warehouse and e['role'] == 'warehouse_supervisor'),
            random.choice(exec_ids)
        )
        for _ in range(n_workers_here):
            role = random.choices(
                ['warehouse_picker', 'warehouse_packer', 'warehouse_loader'],
                weights=[5, 3, 2]
            )[0]
            emp_id = f"EMP-{len(employees) + 1:05d}"
            employees.append(_create_employee(
                emp_id, role, wh_supervisor, warehouse,
                employment_types=EMPLOYMENT_TYPES_WAREHOUSE,
                hire_offset_days=random.randint(90, 2000)
            ))

    # Step 4: customer support
    support_lead = next(
        (e['employee_id'] for e in employees if e['role'] == 'customer_support_lead'),
        random.choice(exec_ids)
    )
    for _ in range(18):
        emp_id = f"EMP-{len(employees) + 1:05d}"
        employees.append(_create_employee(
            emp_id, 'customer_support_agent', support_lead, 'HQ-ZURICH',
            hire_offset_days=random.randint(60, 1800)
        ))

    # Step 5: sales
    for _ in range(12):
        emp_id = f"EMP-{len(employees) + 1:05d}"
        role = random.choice(['sales_rep', 'sales_rep', 'sales_rep', 'account_manager'])
        employees.append(_create_employee(emp_id, role, random.choice(exec_ids), 'HQ-ZURICH',
                                          hire_offset_days=random.randint(100, 2200)))

    # Step 6: engineering
    for _ in range(12):
        emp_id = f"EMP-{len(employees) + 1:05d}"
        role = random.choice(['engineer', 'engineer', 'engineer', 'data_analyst'])
        employees.append(_create_employee(emp_id, role, random.choice(exec_ids), 'HQ-ZURICH',
                                          hire_offset_days=random.randint(150, 2500)))

    # Step 7: finance/hr/marketing
    for role, count in [('finance_analyst', 6), ('hr_specialist', 3), ('marketing_manager', 5)]:
        for _ in range(count):
            emp_id = f"EMP-{len(employees) + 1:05d}"
            employees.append(_create_employee(emp_id, role, random.choice(exec_ids), 'HQ-ZURICH',
                                              hire_offset_days=random.randint(200, 2500)))

    # 4% termination rate (terminated in the past 2 years)
    for emp in employees:
        if random.random() < 0.04 and emp['role'] != 'executive':
            term_days_ago = random.randint(30, 700)
            emp['termination_date'] = (date.today() - timedelta(days=term_days_ago)).strftime('%Y-%m-%d')

    return pd.DataFrame(employees)


def _create_employee(emp_id, role, manager_id, location, employment_types=None, hire_offset_days=365):
    types = employment_types or EMPLOYMENT_TYPES_CORP
    salary_range = ROLE_SALARIES[role]
    salary = round(random.uniform(*salary_range), 2)
    first = _faker.first_name()
    last = _faker.last_name()
    hire_date = date.today() - timedelta(days=hire_offset_days)

    return {
        'employee_id': emp_id,
        'first_name': first,
        'last_name': last,
        'email': f"{first.lower()}.{last.lower()}@ocg.ch".replace(' ', '').replace('ä', 'ae').replace('ö', 'oe').replace('ü', 'ue'),
        'role': role,
        'department': ROLE_TO_DEPT[role],
        'employment_type': random.choice(types),
        'primary_location': location,
        'hire_date': hire_date.strftime('%Y-%m-%d'),
        'termination_date': None,
        'manager_id': manager_id,
        'base_salary_annual': salary,
        'salary_currency': 'CHF',
    }


def generate_warehouse_shifts(employees_df, start_date, end_date):
    """Generate realistic shift schedules for warehouse workers.

    Each worker works ~4-5 shifts per week, 8 hours per shift.
    Skip weekends for some workers (weekend rotation).
    Night shifts for a subset.
    """
    shifts = []

    warehouse_workers = employees_df[
        employees_df['role'].isin(['warehouse_picker', 'warehouse_packer', 'warehouse_loader'])
    ]

    for _, worker in warehouse_workers.iterrows():
        emp_id = worker['employee_id']
        warehouse = worker['primary_location']
        hire_date = pd.to_datetime(worker['hire_date']).date()
        # `worker.get('termination_date')` returns pd.NaT for active employees;
        # NaT is truthy, so the legacy `if worker.get(...)` branch fed NaT into
        # pd.to_datetime().date() and pandas 3.0 then refuses to compare NaT
        # against a plain date. Use pd.isna for an explicit null check.
        _term = worker.get('termination_date')
        term_date = end_date if _term is None or pd.isna(_term) else pd.to_datetime(_term).date()

        effective_start = max(hire_date, start_date)
        effective_end = min(term_date, end_date)

        # Worker preference: weekend worker?
        works_weekends = random.random() < 0.3
        # Night shift worker?
        night_shift = random.random() < 0.15

        current = effective_start
        while current <= effective_end:
            # Monday=0, Sunday=6
            weekday = current.weekday()

            # Skip day?
            if weekday >= 5 and not works_weekends:
                current += timedelta(days=1)
                continue

            # Skip random days (sick days, off days)
            if random.random() < 0.2:
                current += timedelta(days=1)
                continue

            # Build shift
            shift_type = _pick_shift_type(weekday, night_shift)
            shift_start_hour = {'morning': 6, 'afternoon': 14, 'night': 22, 'weekend': 9, 'overtime': 18}[shift_type]
            shift_start = datetime.combine(current, datetime.min.time()) + timedelta(hours=shift_start_hour)

            duration_hours = 8.0
            overtime = 0.0
            if random.random() < 0.12:  # 12% overtime
                overtime = round(random.uniform(1.0, 4.0), 1)
                duration_hours += overtime

            shift_end = shift_start + timedelta(hours=duration_hours)

            # Items handled depends on role
            role = worker['role']
            items_picked = 0
            items_packed = 0
            items_loaded = 0
            if role == 'warehouse_picker':
                items_picked = random.randint(80, 200)  # typical picker rate
            elif role == 'warehouse_packer':
                items_packed = random.randint(60, 150)
            elif role == 'warehouse_loader':
                items_loaded = random.randint(30, 80)

            # Occasional errors (0-3 per shift)
            errors = random.choices([0, 1, 2, 3], weights=[70, 20, 7, 3])[0]

            shifts.append({
                'shift_id': f"SHFT-{uuid.uuid4().hex[:10]}",
                'employee_id': emp_id,
                'warehouse_location': warehouse,
                'shift_date': current.strftime('%Y-%m-%d'),
                'shift_start': shift_start.strftime('%Y-%m-%d %H:%M:%S'),
                'shift_end': shift_end.strftime('%Y-%m-%d %H:%M:%S'),
                'shift_type': shift_type,
                'hours_worked': round(duration_hours, 2),
                'items_picked': items_picked,
                'items_packed': items_packed,
                'items_loaded': items_loaded,
                'errors_reported': errors,
                'overtime_hours': overtime,
            })

            current += timedelta(days=1)

    return pd.DataFrame(shifts)


def _pick_shift_type(weekday, night_shift):
    if weekday >= 5:
        return 'weekend'
    if night_shift:
        return 'night'
    return random.choices(['morning', 'afternoon'], weights=[3, 2])[0]
