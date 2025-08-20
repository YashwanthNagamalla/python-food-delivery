#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Food Delivery Console App (Single File)
--------------------------------------
Features:
- Browse menu by categories
- Add items to cart with quantity
- Update quantity / remove items
- View cart with subtotals, tax, and total
- Apply simple promo codes (optional)
- Checkout receipt (no payment or delivery integration)
- Auto-saves last cart in a temp file during the session

Run:
    python3 food_delivery_app.py
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import json
import os
import sys

# ----------------------- Data Models -----------------------

@dataclass(frozen=True)
class Item:
    id: str
    name: str
    price: float
    category: str
    description: str = ""

class Menu:
    def __init__(self, items: List[Item]):
        self._items = {it.id: it for it in items}
        self._by_cat: Dict[str, List[Item]] = {}
        for it in items:
            self._by_cat.setdefault(it.category, []).append(it)
        # Sort items in categories alphabetically
        for cat in self._by_cat:
            self._by_cat[cat].sort(key=lambda x: x.name.lower())

    def categories(self) -> List[str]:
        return sorted(self._by_cat.keys(), key=str.lower)

    def items_in_category(self, category: str) -> List[Item]:
        return self._by_cat.get(category, [])

    def get(self, item_id: str) -> Optional[Item]:
        return self._items.get(item_id)

    def all_items(self) -> List[Item]:
        return list(self._items.values())

class Cart:
    def __init__(self):
        # item_id -> quantity
        self._lines: Dict[str, int] = {}
        # Simple promo codes dictionary: code -> (type, value)
        # type: "flat" or "percent"
        self._promos = {
            "WELCOME50": ("flat", 50.0),
            "SAVE10": ("percent", 10.0),
        }
        self._applied_promo: Optional[str] = None

    def add(self, item_id: str, qty: int = 1):
        if qty <= 0:
            raise ValueError("Quantity must be positive.")
        self._lines[item_id] = self._lines.get(item_id, 0) + qty

    def update(self, item_id: str, qty: int):
        if qty < 0:
            raise ValueError("Quantity cannot be negative.")
        if qty == 0:
            self._lines.pop(item_id, None)
        else:
            self._lines[item_id] = qty

    def remove(self, item_id: str):
        self._lines.pop(item_id, None)

    def clear(self):
        self._lines.clear()
        self._applied_promo = None

    def items(self) -> Dict[str, int]:
        return dict(self._lines)

    def subtotal(self, menu: Menu) -> float:
        total = 0.0
        for item_id, qty in self._lines.items():
            it = menu.get(item_id)
            if it:
                total += it.price * qty
        return round(total, 2)

    def apply_promo(self, code: str) -> Tuple[bool, str]:
        code = code.strip().upper()
        if code not in self._promos:
            return False, "Invalid promo code."
        self._applied_promo = code
        return True, f"Promo '{code}' applied."

    def promo_discount(self, menu: Menu) -> float:
        if not self._applied_promo:
            return 0.0
        kind, val = self._promos[self._applied_promo]
        sub = self.subtotal(menu)
        if kind == "flat":
            return round(min(val, sub), 2)
        elif kind == "percent":
            return round(sub * (val / 100.0), 2)
        return 0.0

    def tax(self, menu: Menu, tax_rate: float = 5.0) -> float:
        # tax on (subtotal - discount), never below zero
        sub = self.subtotal(menu)
        discount = self.promo_discount(menu)
        base = max(0.0, sub - discount)
        return round(base * (tax_rate / 100.0), 2)

    def total(self, menu: Menu, tax_rate: float = 5.0) -> float:
        sub = self.subtotal(menu)
        discount = self.promo_discount(menu)
        tx = self.tax(menu, tax_rate=tax_rate)
        return round(max(0.0, sub - discount) + tx, 2)

    def applied_promo(self) -> Optional[str]:
        return self._applied_promo

    # -------- Serialization (for simple session persistence) --------
    def to_dict(self) -> dict:
        return {"lines": self._lines, "promo": self._applied_promo}

    @staticmethod
    def from_dict(data: dict) -> "Cart":
        c = Cart()
        c._lines = {k: int(v) for k, v in data.get("lines", {}).items()}
        c._applied_promo = data.get("promo")
        return c

# ----------------------- Sample Menu Data -----------------------

def default_menu() -> Menu:
    items = [
        # Starters
        Item("S01", "Veg Spring Rolls", 120.0, "Starters", "Crispy rolls with mixed veggies."),
        Item("S02", "Chicken 65", 180.0, "Starters", "Spicy deep-fried chicken bites."),
        Item("S03", "Paneer Tikka", 200.0, "Starters", "Marinated paneer grilled to perfection."),

        # Mains
        Item("M01", "Veg Fried Rice", 150.0, "Mains", "Basmati rice tossed with vegetables."),
        Item("M02", "Chicken Biryani", 250.0, "Mains", "Aromatic layered biryani with chicken."),
        Item("M03", "Paneer Butter Masala", 220.0, "Mains", "Creamy tomato-based paneer curry."),
        Item("M04", "Butter Naan", 40.0, "Mains", "Soft naan brushed with butter."),

        # Beverages
        Item("B01", "Masala Chai", 25.0, "Beverages", "Spiced Indian tea."),
        Item("B02", "Cold Coffee", 90.0, "Beverages", "Chilled coffee with milk."),
        Item("B03", "Lemon Soda", 60.0, "Beverages", "Sparkling lemon refreshment."),

        # Desserts
        Item("D01", "Gulab Jamun (2pc)", 70.0, "Desserts", "Soft milk-solid dumplings in syrup."),
        Item("D02", "Brownie with Ice Cream", 140.0, "Desserts", "Warm brownie with vanilla scoop."),
    ]
    return Menu(items)

# ----------------------- UI Helpers -----------------------

def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")

def pause():
    input("\nPress Enter to continue...")

def money(x: float) -> str:
    # Show currency without forcing locale configuration
    return f"₹{x:,.2f}"

def header(title: str):
    print("=" * 60)
    print(title.center(60))
    print("=" * 60)

def print_menu(menu: Menu):
    header("MENU")
    for cat in menu.categories():
        print(f"\n-- {cat} --")
        for it in menu.items_in_category(cat):
            print(f"[{it.id}] {it.name:28} {money(it.price):>10}")
            if it.description:
                print(f"      ↳ {it.description}")
    print("\nTip: Type item ID to add to cart, or 'B' to go back.")

def print_cart(cart: Cart, menu: Menu):
    header("YOUR CART")
    if not cart.items():
        print("Cart is empty.")
        return
    print(f"{'ID':<6}{'Item':<28}{'Qty':>5}{'Price':>10}{'Line Total':>14}")
    print("-" * 60)
    for item_id, qty in cart.items().items():
        it = menu.get(item_id)
        if not it:
            continue
        line = it.price * qty
        print(f"{item_id:<6}{it.name:<28}{qty:>5}{money(it.price):>10}{money(line):>14}")
    print("-" * 60)
    sub = cart.subtotal(menu)
    discount = cart.promo_discount(menu)
    tx = cart.tax(menu)
    ttl = cart.total(menu)
    promo = cart.applied_promo() or "None"
    print(f"{'Subtotal:':>49} {money(sub):>10}")
    print(f"{'Promo ('+promo+'):':>49} -{money(discount):>10}")
    print(f"{'Tax (5%):':>49} {money(tx):>10}")
    print(f"{'TOTAL:':>49} {money(ttl):>10}")

def save_cart(cart: Cart, path: str):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(cart.to_dict(), f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def load_cart(path: str) -> Optional[Cart]:
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return Cart.from_dict(data)
    except Exception:
        return None
    return None

# ----------------------- Application Logic -----------------------

class App:
    SAVE_PATH = os.path.join(os.path.dirname(__file__), ".last_cart.json")

    def __init__(self, menu: Menu):
        self.menu = menu
        self.cart: Cart = load_cart(self.SAVE_PATH) or Cart()

    def main_loop(self):
        while True:
            clear_screen()
            header("FOOD DELIVERY CONSOLE APP")
            print("1) Browse Menu")
            print("2) View Cart")
            print("3) Apply Promo Code")
            print("4) Checkout")
            print("5) Clear Cart")
            print("0) Exit")
            choice = input("\nEnter choice: ").strip()

            if choice == "1":
                self.page_browse()
            elif choice == "2":
                self.page_cart()
            elif choice == "3":
                self.page_promo()
            elif choice == "4":
                self.page_checkout()
            elif choice == "5":
                self.cart.clear()
                save_cart(self.cart, self.SAVE_PATH)
                print("\nCart cleared.")
                pause()
            elif choice == "0":
                print("\nGoodbye!")
                save_cart(self.cart, self.SAVE_PATH)
                break
            else:
                print("Invalid choice.")
                pause()

    # -------- Pages --------

    def page_browse(self):
        while True:
            clear_screen()
            print_menu(self.menu)
            entry = input("\nEnter Item ID (or B to go back): ").strip().upper()
            if entry == "B":
                return
            item = self.menu.get(entry)
            if not item:
                print("Invalid Item ID.")
                pause()
                continue
            qty = self.ask_qty()
            if qty is None:
                continue
            self.cart.add(item.id, qty)
            save_cart(self.cart, self.SAVE_PATH)
            print(f"\nAdded {qty} × {item.name} to cart.")
            pause()

    def ask_qty(self) -> Optional[int]:
        try:
            q = input("Enter quantity: ").strip()
            if q == "":
                return None
            qty = int(q)
            if qty <= 0:
                print("Quantity must be positive.")
                pause()
                return None
            return qty
        except ValueError:
            print("Please enter a valid integer quantity.")
            pause()
            return None

    def page_cart(self):
        while True:
            clear_screen()
            print_cart(self.cart, self.menu)
            print("\nActions: [U]pdate Qty  [R]emove Item  [B]ack")
            action = input("Choose action: ").strip().upper()
            if action == "B":
                return
            elif action == "U":
                item_id = input("Enter Item ID to update: ").strip().upper()
                if not self.menu.get(item_id) or item_id not in self.cart.items():
                    print("Item not in cart.")
                    pause()
                    continue
                qty = self.ask_qty()
                if qty is None:
                    continue
                self.cart.update(item_id, qty)
                save_cart(self.cart, self.SAVE_PATH)
            elif action == "R":
                item_id = input("Enter Item ID to remove: ").strip().upper()
                if item_id not in self.cart.items():
                    print("Item not in cart.")
                    pause()
                    continue
                self.cart.remove(item_id)
                save_cart(self.cart, self.SAVE_PATH)
            else:
                print("Invalid action.")
                pause()

    def page_promo(self):
        clear_screen()
        header("APPLY PROMO CODE")
        code = input("Enter promo code (WELCOME50 / SAVE10) or leave empty: ").strip()
        if not code:
            print("No promo applied.")
            pause()
            return
        ok, msg = self.cart.apply_promo(code)
        save_cart(self.cart, self.SAVE_PATH)
        print(msg)
        pause()

    def page_checkout(self):
        clear_screen()
        if not self.cart.items():
            print("Cart is empty. Add items before checkout.")
            pause()
            return
        header("CHECKOUT")
        print_cart(self.cart, self.menu)
        name = input("\nEnter your name: ").strip() or "Guest"
        addr = input("Enter delivery address: ").strip() or "N/A"
        phone = input("Enter phone number: ").strip() or "N/A"
        confirm = input("\nConfirm order? (Y/N): ").strip().upper()
        if confirm != "Y":
            print("\nOrder cancelled.")
            pause()
            return

        # Generate receipt
        receipt = self.generate_receipt(name, addr, phone)
        receipt_path = os.path.join(os.path.dirname(__file__), "receipt.txt")
        with open(receipt_path, "w", encoding="utf-8") as f:
            f.write(receipt)

        # Clear cart after checkout
        self.cart.clear()
        save_cart(self.cart, self.SAVE_PATH)

        print("\nOrder placed successfully! Receipt saved to 'receipt.txt'.")
        pause()

    def generate_receipt(self, name: str, addr: str, phone: str) -> str:
        lines = []
        lines.append("=" * 50)
        lines.append("ORDER RECEIPT".center(50))
        lines.append("=" * 50)
        lines.append(f"Customer: {name}")
        lines.append(f"Phone:    {phone}")
        lines.append(f"Address:  {addr}")
        lines.append("-" * 50)
        lines.append(f"{'Item':<28}{'Qty':>5}{'Price':>8}{'Total':>9}")
        lines.append("-" * 50)
        for item_id, qty in self.cart.items().items():
            it = self.menu.get(item_id)
            if not it:
                continue
            line_total = it.price * qty
            lines.append(f"{it.name:<28}{qty:>5}{it.price:>8.2f}{line_total:>9.2f}")
        lines.append("-" * 50)
        sub = self.cart.subtotal(self.menu)
        discount = self.cart.promo_discount(self.menu)
        tax = self.cart.tax(self.menu)
        ttl = self.cart.total(self.menu)
        promo = self.cart.applied_promo() or "None"
        lines.append(f"{'Subtotal:':>40} {sub:>9.2f}")
        lines.append(f"{'Promo ('+promo+'):':>40} -{discount:>8.2f}")
        lines.append(f"{'Tax (5%):':>40} {tax:>9.2f}")
        lines.append(f"{'TOTAL:':>40} {ttl:>9.2f}")
        lines.append("=" * 50)
        lines.append("Thank you for your order!")
        return "\n".join(lines)

# ----------------------- Entry Point -----------------------

def main():
    menu = default_menu()
    app = App(menu)
    app.main_loop()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nExiting...")
        sys.exit(0)
