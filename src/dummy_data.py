import random
import pandas as pd
from faker import Faker
from datetime import datetime

fake = Faker()
Faker.seed(42)
random.seed(42)

# Configuration
unique_count = 500
duplicate_count = 500

# Reference data
genders = ["Male", "Female", "Other"]
employment_types = ["Full-Time", "Part-Time", "Contract"]
statuses = ["Active", "On Leave", "Terminated"]
job_titles = ["Data Scientist", "Software Engineer", "HR Manager", "Accountant", "Sales Executive"]
departments = ["Engineering", "HR", "Finance", "Sales", "Marketing"]
countries = ["India", "USA", "UK", "Germany", "Canada"]

def truncate(text, max_len):
    return text[:max_len]

# Generate 500 unique employee records
unique_records = []
for emp_id in range(1, unique_count + 1):
    first_name = truncate(fake.first_name(), 50)
    last_name = truncate(fake.last_name(), 50)
    email = truncate(f"{first_name.lower()}.{last_name.lower()}{emp_id}@example.com", 100)
    phone = truncate(fake.phone_number(), 20)
    dob = fake.date_of_birth(minimum_age=22, maximum_age=60).strftime("%Y-%m-%d")
    gender = truncate(random.choice(genders), 10)
    hire_date = fake.date_between(start_date="-10y", end_date="today").strftime("%Y-%m-%d")
    job_title = truncate(random.choice(job_titles), 100)
    department = truncate(random.choice(departments), 100)
    manager_id = random.randint(1, unique_count)
    salary = round(random.uniform(30000, 150000), 2)
    bonus = round(random.uniform(1000, 10000), 2)
    employment_type = truncate(random.choice(employment_types), 20)
    status = truncate(random.choice(statuses), 20)
    address = truncate(fake.address().replace("\n", ", "), 200)  # TEXT, but keeping it reasonable
    city = truncate(fake.city(), 50)
    state = truncate(fake.state(), 50)
    postal_code = truncate(fake.postcode(), 20)
    country = truncate(random.choice(countries), 50)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    unique_records.append({
        "employee_id": emp_id,
        "first_name": first_name,
        "last_name": last_name,
        "email": email,
        "phone_number": phone,
        "date_of_birth": dob,
        "gender": gender,
        "hire_date": hire_date,
        "job_title": job_title,
        "department": department,
        "manager_id": manager_id,
        "salary": salary,
        "bonus": bonus,
        "employment_type": employment_type,
        "status": status,
        "address": address,
        "city": city,
        "state": state,
        "postal_code": postal_code,
        "country": country,
        "created_at": timestamp,
        "updated_at": timestamp
    })

# Create 500 duplicates
duplicate_records = random.choices(unique_records, k=duplicate_count)

# Combine and shuffle
all_records = unique_records + duplicate_records
random.shuffle(all_records)

# Convert to DataFrame
df = pd.DataFrame(all_records)

# Save to CSV
df.to_csv("employee_data_with_duplicates.csv", index=False)