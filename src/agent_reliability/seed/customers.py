"""Fictional customers with reserved mail domains."""

from datetime import timedelta

from .definitions import AS_OF, Dataset, uid


def customers(data: Dataset) -> None:
    names = [
        "Avni Mehra",
        "Dev Raina",
        "Nisha Dey",
        "Kunal Batra",
        "Ira Menon",
        "Aarav Soni",
        "Riya Kale",
        "Arun Nair",
        "Meera Rao",
        "Vihaan Das",
        "Sana Mir",
        "Pari Shah",
        "Arjun Bose",
        "Dia Roy",
        "Samir Joshi",
        "Leena Jain",
        "Navya Pillai",
        "Anil Sen",
        "Anya Gill",
        "Kiran Iyer",
        "Reva Modi",
        "Neel Pal",
        "Tara Kapur",
        "Kabir Shah",
        "Amrita Kaur",
        "Nikhil Verma",
        "Maya Dev",
        "Aditi Dhar",
        "Rohan Naik",
        "Rahul Ghosh",
        "Alia Rao",
        "Ishan Roy",
        "Anika Anand",
        "Naina Jain",
        "Jay Bedi",
    ]
    for i, name in enumerate(names, 1):
        key = f"C{i:02}"
        created = AS_OF - timedelta(days=500 - i * 9)
        data.tables["customers"][key] = {
            "customer_id": uid(key),
            "name": name,
            "email": name.lower().replace(" ", ".") + "@example.com",
            "membership_tier": "gold"
            if i in (1, 4, 9, 19)
            else "silver"
            if i in (2, 6, 8, 10, 12, 15, 18, 21, 30)
            else "standard",
            "refund_destination_verified": i % 5 in (0, 1, 2),
            "is_active": i not in (31, 33, 35),
            "created_at": created,
            "updated_at": AS_OF - timedelta(days=1) if i == 31 else created,
        }
