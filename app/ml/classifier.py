import os
import numpy as np
import joblib
import random
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from typing import Tuple

MODEL_PATH = os.path.join(os.path.dirname(__file__), "model.joblib")

CATEGORIES = ["Food", "Transport", "Shopping", "Bills", "Entertainment", "Health", "Other"]

TRAINING_DATA = {
    "Food": {
        "merchants": [
            "Zomato", "Swiggy", "McDonald's", "KFC", "Dominos", "Pizza Hut",
            "Starbucks", "Cafe Coffee Day", "Haldiram's", "Barbeque Nation",
            "Subway", "Burger King", "Local Restaurant", "Dhaba", "Canteen",
        ],
        "amount_range": (50, 1500),
    },
    "Transport": {
        "merchants": [
            "Ola", "Uber", "Rapido", "Metro Rail", "IRCTC", "IndiGo",
            "SpiceJet", "BMTC Bus", "Fuel Station", "HP Petrol", "Indian Oil",
            "Auto Rickshaw", "Cab", "Taxi", "BluSmart",
        ],
        "amount_range": (20, 8000),
    },
    "Shopping": {
        "merchants": [
            "Amazon", "Flipkart", "Myntra", "Ajio", "Meesho", "Nykaa",
            "Reliance Trends", "Zara", "H&M", "Decathlon", "DMart",
            "Big Bazaar", "More Supermarket", "Lifestyle", "Shoppers Stop",
        ],
        "amount_range": (200, 15000),
    },
    "Bills": {
        "merchants": [
            "BESCOM Electricity", "Jio Recharge", "Airtel", "BSNL",
            "BBMP Property Tax", "Water Board", "Gas Booking", "LPG",
            "Netflix Bill", "Amazon Prime", "Broadband", "Society Maintenance",
            "Insurance Premium", "EMI", "Loan",
        ],
        "amount_range": (100, 10000),
    },
    "Entertainment": {
        "merchants": [
            "Netflix", "Hotstar", "Amazon Prime Video", "BookMyShow",
            "PVR Cinemas", "INOX", "Spotify", "YouTube Premium",
            "Gaming Recharge", "Steam", "PlayStation", "Amusement Park",
            "Concert Ticket", "Event Pass", "Theme Park",
        ],
        "amount_range": (100, 3000),
    },
    "Health": {
        "merchants": [
            "Apollo Pharmacy", "Medplus", "1mg", "Netmeds", "PharmEasy",
            "Columbia Asia Hospital", "Manipal Hospital", "Lab Test",
            "Thyrocare", "Dr. Lal PathLabs", "Practo", "Dentist",
            "Eye Clinic", "Gym Membership", "Yoga Class",
        ],
        "amount_range": (50, 8000),
    },
    "Other": {
        "merchants": [
            "ATM Withdrawal", "Charity Donation", "Gift Shop", "Stationery",
            "Book Store", "Hardware Store", "Salon", "Barber", "Laundry",
            "Dry Cleaner", "Pet Shop", "Nursery", "Temple Donation",
            "Miscellaneous", "Unknown Merchant",
        ],
        "amount_range": (50, 5000),
    },
}


def _generate_training_samples(n_per_category: int = 200):
    texts, amounts, labels = [], [], []
    for category, info in TRAINING_DATA.items():
        for _ in range(n_per_category):
            merchant = random.choice(info["merchants"])
            if random.random() < 0.3:
                merchant = merchant.upper()
            amount = random.uniform(*info["amount_range"])
            texts.append(merchant)
            amounts.append(np.log1p(amount))
            labels.append(category)
    return texts, amounts, labels


def train_and_save():
    """Train the classifier on synthetic data and save to disk."""
    print("Generating training data...")
    texts, amounts, labels = _generate_training_samples(200)

    amounts_arr = np.array(amounts).reshape(-1, 1)

    tfidf          = TfidfVectorizer(max_features=500, ngram_range=(1, 2), analyzer="char_wb")
    tfidf_features = tfidf.fit_transform(texts)

    from scipy.sparse import hstack, csr_matrix
    X = hstack([tfidf_features, csr_matrix(amounts_arr)])

    clf = RandomForestClassifier(n_estimators=200, random_state=42, n_jobs=-1)
    clf.fit(X, labels)

    joblib.dump({"clf": clf, "tfidf": tfidf}, MODEL_PATH)
    print(f"Model saved to {MODEL_PATH}")


def _load_model():
    if not os.path.exists(MODEL_PATH):
        print("Model not found — training now (this takes ~10 seconds)...")
        train_and_save()
    return joblib.load(MODEL_PATH)


_model_cache = None


def predict(merchant: str, amount: float) -> Tuple[str, float]:
    """Predict category and return (category, confidence_0_to_1)."""
    global _model_cache
    if _model_cache is None:
        _model_cache = _load_model()

    from scipy.sparse import hstack, csr_matrix

    clf   = _model_cache["clf"]
    tfidf = _model_cache["tfidf"]

    merchant_str = merchant or "unknown"
    tfidf_feat   = tfidf.transform([merchant_str])
    amount_feat  = csr_matrix([[np.log1p(amount or 0)]])
    X            = hstack([tfidf_feat, amount_feat])

    category   = clf.predict(X)[0]
    proba      = clf.predict_proba(X)[0]
    confidence = float(proba.max())

    return category, confidence


if __name__ == "__main__":
    train_and_save()
    print("Testing predictions:")
    tests = [
        ("Zomato", 450),
        ("Uber", 200),
        ("Amazon", 1500),
        ("Apollo Pharmacy", 350),
        ("Netflix", 649),
    ]
    for merchant, amount in tests:
        cat, conf = predict(merchant, amount)
        print(f"  {merchant} ₹{amount} → {cat} ({conf:.0%} confidence)")
