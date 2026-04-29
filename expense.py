import tkinter as tk
from tkinter import messagebox
import csv
import os
from datetime import datetime

FILE_NAME = "expenses.csv"

# ---------------- FILE HANDLING ---------------- #
def load_expenses():
    """Load expenses from file into listbox"""
    listbox.delete(0, tk.END)

    if os.path.exists(FILE_NAME):
        with open(FILE_NAME, "r") as file:
            reader = csv.reader(file)
            for row in reader:
                listbox.insert(tk.END, f"{row[0]} | {row[1]} | ₹{row[2]}")


def save_expense(date, category, amount):
    """Save expense to CSV file"""
    with open(FILE_NAME, "a", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([date, category, amount])


# ---------------- FUNCTIONS ---------------- #
def add_expense():
    date = date_entry.get()
    category = category_entry.get()
    amount = amount_entry.get()

    if not date or not category or not amount:
        messagebox.showerror("Error", "All fields are required!")
        return

    try:
        float(amount)
    except ValueError:
        messagebox.showerror("Error", "Amount must be a number!")
        return

    save_expense(date, category, amount)
    load_expenses()

    messagebox.showinfo("Success", "Expense added successfully!")

    date_entry.delete(0, tk.END)
    category_entry.delete(0, tk.END)
    amount_entry.delete(0, tk.END)


def delete_expense():
    selected = listbox.curselection()

    if not selected:
        messagebox.showerror("Error", "Select an item to delete")
        return

    index = selected[0]

    # Read all data
    with open(FILE_NAME, "r") as file:
        rows = list(csv.reader(file))

    # Remove selected
    rows.pop(index)

    # Write back
    with open(FILE_NAME, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerows(rows)

    load_expenses()
    messagebox.showinfo("Deleted", "Expense deleted!")


def calculate_total():
    total = 0

    if os.path.exists(FILE_NAME):
        with open(FILE_NAME, "r") as file:
            reader = csv.reader(file)
            for row in reader:
                total += float(row[2])

    messagebox.showinfo("Total Expense", f"Total = ₹{total}")


def set_today_date():
    today = datetime.now().strftime("%Y-%m-%d")
    date_entry.delete(0, tk.END)
    date_entry.insert(0, today)


# ---------------- GUI ---------------- #
root = tk.Tk()
root.title("Expense Tracker")
root.geometry("450x500")

# Labels
tk.Label(root, text="Date (YYYY-MM-DD)").pack()
date_entry = tk.Entry(root)
date_entry.pack()

tk.Button(root, text="Use Today's Date", command=set_today_date).pack()

tk.Label(root, text="Category").pack()
category_entry = tk.Entry(root)
category_entry.pack()

tk.Label(root, text="Amount").pack()
amount_entry = tk.Entry(root)
amount_entry.pack()

# Buttons
tk.Button(root, text="Add Expense", command=add_expense).pack(pady=5)
tk.Button(root, text="Delete Selected", command=delete_expense).pack(pady=5)
tk.Button(root, text="Calculate Total", command=calculate_total).pack(pady=5)

# Listbox
listbox = tk.Listbox(root, width=50, height=15)
listbox.pack(pady=10)

# Load data on start
load_expenses()

root.mainloop()