
from fastapi import APIRouter

router = APIRouter(
    prefix="/employees",
    tags=["Employees"]
)

# Intentionally retained objects
employees = []


@router.get("/leak")
async def create_employee_leak():

    for i in range(10000):
        employees.append({
            "employee_id": i,
            "name": f"Employee-{i}",
            "department": "Development",
            "description": "Testing memory allocation" * 20
        })

    return {
        "message": "Employees created",
        "total_employees": len(employees)
    }
