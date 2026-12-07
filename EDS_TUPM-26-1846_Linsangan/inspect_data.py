import pandas as pd
df = pd.read_csv("data/raw/measures_v2.csv")
print(df.shape)
print(df.isna().sum())
print("duplicates:", df.duplicated().sum())
print(df.describe().T[["min", "mean", "max"]])
sizes = df.groupby("profile_id").size()
print(sizes.describe())
print(sizes.sort_index().to_string())