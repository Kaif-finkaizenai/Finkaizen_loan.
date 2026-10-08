"""Static DUMMY analytics used to make dashboards look lived-in (clearly simulated – no real data)."""
MONTHS = ["Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct"]
DISBURSED = [38, 46, 52, 49, 63, 71, 78, 86]          # ₹ lakh
COLLECTED = [22, 29, 35, 41, 47, 55, 61, 69]          # ₹ lakh
APPLICATIONS = [120, 148, 171, 160, 205, 233, 249, 281]
APPROVAL_RATE = [58, 60, 59, 63, 64, 66, 65, 68]
CITIES = [("Mumbai", 1_420_000, 31), ("Bengaluru", 1_180_000, 27), ("Delhi NCR", 980_000, 22), ("Pune", 640_000, 14), ("Hyderabad", 560_000, 12), ("Chennai", 410_000, 9)]
PRODUCT_MIX = {"Personal Loan": 62, "Vehicle Loan": 14, "Education Loan": 9, "Home Loan": 8, "Business Loan": 5, "Consumer Loan": 2}
HEAT_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
HEAT_SLOTS = ["9-11", "11-13", "13-15", "15-17", "17-19", "19-21"]
HEAT = [[8, 14, 11, 12, 9, 5], [10, 16, 12, 13, 10, 6], [9, 15, 13, 14, 11, 7], [11, 17, 12, 15, 12, 8], [12, 18, 14, 16, 13, 9], [6, 9, 8, 7, 6, 4], [3, 5, 4, 4, 3, 2]]
ACTIVITY = [("Ishita Kapoor", "Loan approved · Personal Loan", "₹3,50,000"), ("Arjun Reddy", "Mandate activated · HDFC", "₹2,00,000"), ("Fatima Khan", "Sent to manual review", "₹2,50,000"),
            ("Rohan Das", "Application rejected · low score", "₹1,50,000"), ("Divya Menon", "Bank statement verified", "—"), ("Aditya Joshi", "First EMI collected", "₹9,875")]
TEAM_LOAD = {"Sales": 74, "Credit Risk": 88, "NACH Ops": 52, "Collection": 67, "Finance": 45}
