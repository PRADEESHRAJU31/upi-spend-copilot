import csv, random
from datetime import datetime, timedelta
random.seed(7)
rows = []
def add(day, hm, desc, amt, typ="DEBIT"):
    d = datetime.strptime(f"{day} {hm}", "%Y-%m-%d %H:%M:%S")
    rows.append([d, desc, amt, typ, str(random.randint(10**11, 10**12 - 1))])

start = datetime(2026, 11, 1)
shops = [("ZOMATO",120,350),("SWIGGY",100,300),("TEASTALL",15,60),("RAPIDO",40,150),
         ("METRO CMRL",20,60),("ZEPTO",80,400),("CANTEEN",30,120)]
for i in range(50):
    day = (start + timedelta(i)).strftime("%Y-%m-%d")
    for _ in range(random.choice([2,3,3])):
        name, lo, hi = random.choice(shops)
        add(day, f"{random.randint(8,21):02}:{random.randint(0,59):02}:00",
            f"UPI/{name}/{random.randint(10000,99999)}@ybl", random.randint(lo,hi))
    if i % 6 == 3:
        add(day, "01:12:00", f"UPI/SWIGGY/{random.randint(10000,99999)}@ybl", random.randint(250,450))

for m in ("11", "12"):
    add(f"2026-{m}-01", "09:00:00", "NEFT/STIPEND CREDIT", 12000, "CREDIT")
    add(f"2026-{m}-05", "06:00:00", "UPI AUTOPAY/STREAMBOX/mandate@okaxis", 299)
    add(f"2026-{m}-10", "11:00:00", "UPI/CREDITCARD BILL PAYMENT", 2500)
add("2026-11-12", "14:00:00", "UPI/SELF TRANSFER/OWN A/C XXXX4321", 10000)
add("2026-11-15", "10:00:00", "UPI/PAYTM WALLET TOPUP", 1000)
add("2026-11-18", "16:00:00", "UPI/MYNTRA/ORDER8812@icici", 1499)
add("2026-11-24", "12:00:00", "UPI/MYNTRA/REFUND ORDER8812", 1499, "CREDIT")
add("2026-12-12", "20:30:00", "UPI/ZOMATO/GROUPDINNER@ybl", 1200)
add("2026-12-13", "09:10:00", "UPI/P2P/ARUN/9876543210@upi/dinner", 400, "CREDIT")
add("2026-12-18", "18:00:00", "UPI/INDIANOIL/FUEL@sbi", 650)
add("2026-12-18", "18:01:30", "UPI/INDIANOIL/FUEL@sbi", 650)

rows.sort()
net = sum(a if t == "CREDIT" else -a for _, _, a, t, _ in rows)
bal = 2600 - net
with open("mock_upi_transactions.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["datetime","description","amount","type","utr","balance"])
    for d, desc, a, t, utr in rows:
        bal += a if t == "CREDIT" else -a
        w.writerow([d, desc, a, t, utr, bal])
print(len(rows), "rows written")
