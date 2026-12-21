import pandas as pd

NOT_SPEND = ["SELF TRANSFER", "CREDITCARD BILL", "WALLET TOPUP"]

COLUMNS = ["datetime", "description", "amount", "type", "utr", "balance"]

def read_pdf(file):
    """Reads a text PDF with one bordered table that has the columns above."""
    import pdfplumber
    rows = []
    with pdfplumber.open(file) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                rows += [r for r in table if r != COLUMNS]
    if not rows or len(rows[0]) != len(COLUMNS):
        raise ValueError("No transaction table in the supported layout")
    return pd.DataFrame(rows, columns=COLUMNS)

def load(file):
    if str(getattr(file, "name", file)).lower().endswith(".pdf"):
        df = read_pdf(file)
    else:
        df = pd.read_csv(file, dtype={"utr": str})
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {', '.join(missing)}")
    df["datetime"] = pd.to_datetime(df["datetime"])
    df[["amount", "balance"]] = df[["amount", "balance"]].apply(pd.to_numeric)
    return df.sort_values("datetime").reset_index(drop=True)

def true_spend(df):
    debits = df[df["type"] == "DEBIT"]
    moved = debits[debits["description"].str.contains("|".join(NOT_SPEND))]
    refunds = df[(df["type"] == "CREDIT") & df["description"].str.contains("REFUND")]
    total = int(debits["amount"].sum())
    money_moved = int(moved["amount"].sum())
    refunded = int(refunds["amount"].sum())
    return {"All debits": total, "Money moved": money_moved,
            "Refunds": refunded, "True spend": total - money_moved - refunded}

def duplicates(df, seconds=90):
    d = df[df["type"] == "DEBIT"]
    gap = d.groupby(["description", "amount"])["datetime"].diff().dt.total_seconds()
    return d[gap <= seconds]

def group_split(df, people=3, bill_word="GROUPDINNER"):
    bills = df[(df["type"] == "DEBIT") & df["description"].str.contains(bill_word)]
    if bills.empty:
        return None
    bill = bills.iloc[-1]
    later = df[(df["datetime"] > bill["datetime"]) &
               (df["datetime"] <= bill["datetime"] + pd.Timedelta(days=3))]
    paid = later[(later["type"] == "CREDIT") & later["description"].str.contains("P2P")]
    total = int(bill["amount"])
    share = round(total / people)
    received = int(paid["amount"].sum())
    return {"Bill": total, "Your share": share, "Friends paid": received,
            "Still owed to you": max(total - share - received, 0)}

def daily_spend(df, days=30):
    """Average small everyday spend per day (payments under Rs 500)."""
    end = df["datetime"].max().normalize()
    start = end - pd.Timedelta(days=days - 1)
    d = df[(df["datetime"] >= start) & (df["type"] == "DEBIT") & (df["amount"] < 500)
           & ~df["description"].str.contains("AUTOPAY")]
    return round(d["amount"].sum() / days)

def forecast(df, bills=0):
    """Balance for each day from tomorrow until income on the 1st."""
    today = df["datetime"].max().normalize()
    income_day = today + pd.offsets.MonthBegin(1)
    dates = pd.date_range(today + pd.Timedelta(days=1), income_day - pd.Timedelta(days=1))
    balance = int(df["balance"].iloc[-1]) - bills
    per_day = daily_spend(df)
    values = [balance - per_day * (i + 1) for i in range(len(dates))]
    return pd.DataFrame({"date": dates, "balance": values})

def can_afford(df, price, bills=0, buffer=500):
    days = len(forecast(df, bills))
    free = int(df["balance"].iloc[-1]) - bills - daily_spend(df) * days - buffer
    if free <= 0 or price > 0.8 * free:
        verdict = "Risky"
    elif price > 0.5 * free:
        verdict = "Tight"
    else:
        verdict = "Safe"
    return verdict, free
