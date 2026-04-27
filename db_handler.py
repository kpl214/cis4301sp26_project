from typing import Any
from MARIADB_CREDS import DB_CONFIG
from mariadb import connect
from models.RentalHistory import RentalHistory
from models.Waitlist import Waitlist
from models.Item import Item
from models.Rental import Rental
from models.Customer import Customer
from datetime import date, timedelta


conn = connect(user=DB_CONFIG["username"], password=DB_CONFIG["password"], host=DB_CONFIG["host"],
               database=DB_CONFIG["database"], port=DB_CONFIG["port"])


cur = conn.cursor()


def add_item(new_item: Item = None):
    """
    Inserts a new item into the item table.
    """
    cur.execute("SELECT MAX(i_item_sk) FROM item")
    max_sk = cur.fetchone()[0]
    new_sk = 1 if max_sk is None else max_sk + 1
    rec_start_date = f"{new_item.start_year}-01-01"

    cur.execute(
        """
        INSERT INTO item (
            i_item_sk,
            i_item_id,
            i_rec_start_date,
            i_product_name,
            i_brand,
            i_class,
            i_category,
            i_manufact,
            i_current_price,
            i_num_owned
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            new_sk,
            new_item.item_id,
            rec_start_date,
            new_item.product_name,
            new_item.brand,
            None,
            new_item.category,
            new_item.manufact,
            new_item.current_price,
            new_item.num_owned
        )
    )


def add_customer(new_customer: Customer = None):
    """
    Inserts a new customer into customer_address first,
    then inserts the customer into customer.
    """
    cur.execute("SELECT MAX(ca_address_sk) FROM customer_address")
    max_addr_sk = cur.fetchone()[0]
    new_addr_sk = 1 if max_addr_sk is None else max_addr_sk + 1

    cur.execute("SELECT MAX(c_customer_sk) FROM customer")
    max_customer_sk = cur.fetchone()[0]
    new_customer_sk = 1 if max_customer_sk is None else max_customer_sk + 1

    first_name, last_name = new_customer.name.split(" ", 1)
    street_part, city, state_zip = [part.strip() for part in new_customer.address.split(",", 2)]

    street_number, street_name = street_part.split(" ", 1)

    state_zip_parts = state_zip.split(" ", 1)
    state = state_zip_parts[0]
    zip_code = state_zip_parts[1] if len(state_zip_parts) > 1 else ""

    cur.execute(
        """
        INSERT INTO customer_address (
            ca_address_sk,
            ca_street_number,
            ca_street_name,
            ca_city,
            ca_state,
            ca_zip
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            new_addr_sk,
            street_number,
            street_name,
            city,
            state,
            zip_code
        )
    )

    cur.execute(
        """
        INSERT INTO customer (
            c_customer_sk,
            c_customer_id,
            c_first_name,
            c_last_name,
            c_email_address,
            c_current_addr_sk
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            new_customer_sk,
            new_customer.customer_id,
            first_name,
            last_name,
            new_customer.email,
            new_addr_sk
        )
    )


def edit_customer(original_customer_id: str = None, new_customer: Customer = None):
    """
    original_customer_id - A string containing the customer id for the customer to be edited.
    new_customer - A Customer object containing attributes to update. If an attribute is None, it should not be altered.
    """
    cur.execute(
        "SELECT c_current_addr_sk FROM customer WHERE c_customer_id = ?",
        (original_customer_id,),
    )
    row = cur.fetchone()
    if row is None:
        return
    addr_sk = row[0]
    customer_updates = []
    customer_params = []
    if new_customer.customer_id is not None:
        customer_updates.append("c_customer_id = ?")
        customer_params.append(new_customer.customer_id)

    if new_customer.name is not None:
        first_name, last_name = new_customer.name.split(" ", 1)
        customer_updates.append("c_first_name = ?")
        customer_params.append(first_name)
        customer_updates.append("c_last_name = ?")
        customer_params.append(last_name)

    if new_customer.email is not None:
        customer_updates.append("c_email_address = ?")
        customer_params.append(new_customer.email)

    if customer_updates:
        customer_params.append(original_customer_id)
        cur.execute(
            f"UPDATE customer SET {', '.join(customer_updates)} WHERE c_customer_id = ?",
            tuple(customer_params),
        )

    if new_customer.address is not None:
        street_part, city, state_zip = [part.strip() for part in new_customer.address.split(",", 2)]
        street_number, street_name = street_part.split(" ", 1)
        state_zip_parts = state_zip.split(" ", 1)
        state = state_zip_parts[0]
        zip_code = state_zip_parts[1] if len(state_zip_parts) > 1 else ""
        cur.execute(
            """
            UPDATE customer_address
            SET ca_street_number = ?, ca_street_name = ?, ca_city = ?, ca_state = ?, ca_zip = ?
            WHERE ca_address_sk = ?
            """,
            (street_number, street_name, city, state, zip_code, addr_sk),
        )


def rent_item(item_id: str = None, customer_id: str = None):
    """
    item_id - A string containing the Item ID for the item being rented.
    customer_id - A string containing the customer id of the customer renting the item.
    """
    today = date.today()
    due_date = today + timedelta(days=14)
    cur.execute(
        "INSERT INTO rental (item_id, customer_id, rental_date, due_date) VALUES (?, ?, ?, ?)",
        (item_id, customer_id, str(today), str(due_date)),
    )


def waitlist_customer(item_id: str = None, customer_id: str = None) -> int:
    """
    Returns the customer's new place in line.
    """
    new_place = line_length(item_id) + 1
    cur.execute(
        "INSERT INTO waitlist (item_id, customer_id, place_in_line) VALUES (?, ?, ?)",
        (item_id, customer_id, new_place),
    )
    return new_place

def update_waitlist(item_id: str = None):
    """
    Removes person at position 1 and shifts everyone else down by 1.
    """
    cur.execute(
      "DELETE FROM waitlist WHERE item_id = ? AND place_in_line = 1",
      (item_id,),
    )
    cur.execute(
        "UPDATE waitlist SET place_in_line = place_in_line - 1 WHERE item_id = ?",
        (item_id,),
  )


def return_item(item_id: str = None, customer_id: str = None):
    """
    Moves a rental from rental to rental_history with return_date = today.
    """
    cur.execute(
      "SELECT rental_date, due_date FROM rental WHERE item_id = ? AND customer_id = ?",
      (item_id, customer_id),
    )
    row = cur.fetchone()
    if row is None:
        return
    rental_date, due_date = row
    today = date.today()
    cur.execute(
        "INSERT INTO rental_history (item_id, customer_id, rental_date, due_date, return_date) "
        "VALUES (?, ?, ?, ?, ?)",
        (item_id, customer_id, str(rental_date), str(due_date), str(today)),
    )
    cur.execute(
        "DELETE FROM rental WHERE item_id = ? AND customer_id = ?",
        (item_id, customer_id),
    )


def grant_extension(item_id: str = None, customer_id: str = None):
    """
    Adds 14 days to the due_date.
    """
    cur.execute(
      "UPDATE rental "
      "SET due_date = DATE_ADD(due_date, INTERVAL 14 DAY) "
      "WHERE item_id = ? AND customer_id = ?",
      (item_id, customer_id),
    )


def get_filtered_items(filter_attributes: Item = None,
                       use_patterns: bool = False,
                       min_price: float = -1,
                       max_price: float = -1,
                       min_start_year: int = -1,
                       max_start_year: int = -1) -> list[Item]:
    """
    Returns a list of Item objects matching the filters.
    """
    query = """
        SELECT i_item_id, i_product_name, i_brand, i_category,
                i_manufact, i_current_price, YEAR(i_rec_start_date),
                i_num_owned
        FROM item
        WHERE 1=1
    
    """
    params = []

    if filter_attributes:
        if filter_attributes.item_id:
            query += " AND i_item_id {} ?".format("LIKE" if use_patterns else "=")
            params.append(filter_attributes.item_id)
        
        if filter_attributes.product_name:
            query += " AND i_product_name {} ?".format("LIKE" if use_patterns else "=")
            params.append(filter_attributes.product_name)

        if filter_attributes.brand:
            query += " AND i_brand {} ?".format("LIKE" if use_patterns else "=")
            params.append(filter_attributes.brand)

        if filter_attributes.category:
            query += " AND i_category {} ?".format("LIKE" if use_patterns else "=")
            params.append(filter_attributes.category)

    if min_price != -1:
        query += " AND i_current_price >= ?"
        params.append(min_price)
    
    if max_price != -1:
        query += " AND i_current_price <= ?"
        params.append(max_price)

    if min_start_year != -1:
        query += " AND YEAR(i_rec_start_date) >= ?"
        params.append(min_start_year)

    if max_start_year != -1:
        query += " AND YEAR(i_rec_start_date) <= ?"
        params.append(max_start_year)

    cur.execute(query, tuple(params))
    rows = cur.fetchall()

    results = []
    for row in rows:
        results.append(Item(
            row[0].strip(),
            row[1].strip(),
            row[2].strip(),
            row[3].strip(),
            row[4].strip(),
            float(row[5]),
            int(row[6]),
            int(row[7])
        ))

    return results


def get_filtered_customers(filter_attributes: Customer = None, use_patterns: bool = False) -> list[Customer]:
    """
    Returns a list of Customer objects matching the filters.
    """
    query = """
        SELECT c.c_customer_id,
               CONCAT(c.c_first_name, ' ', c.c_last_name),
               CONCAT(a.ca_street_number, ' ', a.ca_street_name, ', ',
                      a.ca_city, ', ', a.ca_state, ' ', a.ca_zip),
               c.c_email_address
        FROM customer c
        JOIN customer_address a ON c.c_current_addr_sk = a.ca_address_sk
        WHERE 1=1
    """
    params = []

    if filter_attributes:
        if filter_attributes.customer_id:
            query += " AND c.c_customer_id {} ?".format("LIKE" if use_patterns else "=")
            params.append(filter_attributes.customer_id)
        
        if filter_attributes.name:
            query += " AND CONCAT(c.c_first_name, ' ', c.c_last_name) {} ?".format("LIKE" if use_patterns else "=")
            params.append(filter_attributes.name)

        if filter_attributes.email:
            query += " AND c.c_email_address {} ?".format("LIKE" if use_patterns else "=")
            params.append(filter_attributes.email)

    cur.execute(query, tuple(params))
    rows = cur.fetchall()

    return [
        Customer(row[0].strip(), row[1].strip(), row[2].strip(), row[3].strip())
        for row in rows
    ]


def get_filtered_rentals(filter_attributes: Rental = None,
                         min_rental_date: str = None,
                         max_rental_date: str = None,
                         min_due_date: str = None,
                         max_due_date: str = None) -> list[Rental]:
    """
    Returns a list of Rental objects matching the filters.
    """
    query = """
        SELECT item_id, customer_id, rental_date, due_date
        FROM rental
        WHERE 1=1
    """
    params = []

    if filter_attributes:
        if filter_attributes.item_id:
            query += " AND item_id = ?"
            params.append(filter_attributes.item_id)

        if filter_attributes.customer_id:
            query += " AND customer_id = ?"
            params.append(filter_attributes.customer_id)

    if min_rental_date:
        query += " AND rental_date >= ?"
        params.append(min_rental_date)

    if max_rental_date:
        query += " AND rental_date <= ?"
        params.append(max_rental_date)

    if min_due_date:
        query += " AND due_date >= ?"
        params.append(min_due_date)

    if max_due_date:
        query += " AND due_date <= ?"
        params.append(max_due_date)

    cur.execute(query, tuple(params))
    rows = cur.fetchall()

    return [
        Rental(row[0].strip(), row[1].strip(), str(row[2]), str(row[3]))
        for row in rows
    ]

    


def get_filtered_rental_histories(filter_attributes: RentalHistory = None,
                                  min_rental_date: str = None,
                                  max_rental_date: str = None,
                                  min_due_date: str = None,
                                  max_due_date: str = None,
                                  min_return_date: str = None,
                                  max_return_date: str = None) -> list[RentalHistory]:
    """
    Returns a list of RentalHistory objects matching the filters.
    """
    query = """
        SELECT item_id, customer_id, rental_date, due_date, return_date
        FROM rental_history
        WHERE 1=1
    """
    params = []

    if filter_attributes:
        if filter_attributes.item_id:
            query += " AND item_id = ?"
            params.append(filter_attributes.item_id)

        if filter_attributes.customer_id:
            query += " AND customer_id = ?"
            params.append(filter_attributes.customer_id)

    if min_rental_date:
        query += " AND rental_date >= ?"
        params.append(min_rental_date)

    if max_rental_date:
        query += " AND rental_date <= ?"
        params.append(max_rental_date)

    if min_due_date:
        query += " AND due_date >= ?"
        params.append(min_due_date)

    if max_due_date:
        query += " AND due_date <= ?"
        params.append(max_due_date)

    if min_return_date:
        query += " AND return_date >= ?"
        params.append(min_return_date)

    if max_return_date:
        query += " AND return_date <= ?"
        params.append(max_return_date)

    cur.execute(query, tuple(params))
    rows = cur.fetchall()

    return [
        RentalHistory(row[0].strip(), row[1].strip(), str(row[2]), str(row[3]), str(row[4]))
        for row in rows
    ]


def get_filtered_waitlist(filter_attributes: Waitlist = None,
                          min_place_in_line: int = -1,
                          max_place_in_line: int = -1) -> list[Waitlist]:
    """
    Returns a list of Waitlist objects matching the filters.
    """
    query = """
        SELECT item_id, customer_id, place_in_line
        FROM waitlist
        WHERE 1=1
    """
    params = []

    if filter_attributes:
        if filter_attributes.item_id:
            query += " AND item_id = ?"
            params.append(filter_attributes.item_id)

        if filter_attributes.customer_id:
            query += " AND customer_id = ?"
            params.append(filter_attributes.customer_id)

    if min_place_in_line != -1:
        query += " AND place_in_line >= ?"
        params.append(min_place_in_line)

    if max_place_in_line != -1:
        query += " AND place_in_line <= ?"
        params.append(max_place_in_line)

    cur.execute(query, tuple(params))
    rows = cur.fetchall()

    return [
        Waitlist(row[0].strip(), row[1].strip(), int(row[2]))
        for row in rows
    ]


def number_in_stock(item_id: str = None) -> int:
    """
    Returns num_owned - active rentals. Returns -1 if item doesn't exist.
    """
    cur.execute(
      "SELECT i_num_owned FROM item WHERE i_item_id = ?",
      (item_id,),
    )
    item_row = cur.fetchone()
    if item_row is None:
        return -1
    num_owned = item_row[0]
    cur.execute(
        "SELECT COUNT(*) FROM rental WHERE item_id = ?",
        (item_id,),
    )
    active_rentals = cur.fetchone()[0]
    return num_owned - active_rentals


def place_in_line(item_id: str = None, customer_id: str = None) -> int:
    """
    Returns the customer's place_in_line, or -1 if not on waitlist.
    """
    cur.execute(
      "SELECT place_in_line FROM waitlist WHERE item_id = ? AND customer_id = ?",
      (item_id, customer_id),
    )
    row = cur.fetchone()
    if row is None:
        return -1
    return row[0]


def line_length(item_id: str = None) -> int:
    """
    Returns how many people are on the waitlist for this item.
    """
    cur.execute(
      "SELECT COUNT(*) FROM waitlist WHERE item_id = ?",
      (item_id,),
    )
    return cur.fetchone()[0]


def save_changes():
    """
    Commits all changes made to the db.
    """
    conn.commit()


def close_connection():
    """
    Closes the cursor and connection.
    """
    cur.close()
    conn.close()
