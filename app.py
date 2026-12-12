from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from db import get_db_connection
import os
import random
from datetime import datetime, timedelta
from google import genai

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET_KEY') or os.urandom(32)

# ==========================================
# Gemini API সেটআপ
# ==========================================
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')
client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None

# ==========================================
# ১২ ঘণ্টার ফরম্যাটে (AM/PM) সময় দেখানোর ফাংশন
# ==========================================
@app.template_filter('format_time')
def format_time(value):
    if not value:
        return value
    if isinstance(value, timedelta):
        total_seconds = int(value.total_seconds())
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        time_str = f"{hours:02d}:{minutes:02d}:00"
    else:
        time_str = str(value)
    try:
        if len(time_str) == 8:
            time_obj = datetime.strptime(time_str, '%H:%M:%S')
        elif len(time_str) == 5:
            time_obj = datetime.strptime(time_str, '%H:%M')
        else:
            time_obj = datetime.strptime(time_str, '%H:%M:%S')
        return time_obj.strftime('%I:%M %p')
    except:
        return value

# ==========================================
# ৭ দিনের অটোমেটিক জার্নি জেনারেটর
# ==========================================
def generate_journeys():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT train_id FROM Train")
    trains = cursor.fetchall()
    
    if trains:
        for day in range(7):
            journey_date = (datetime.now() + timedelta(days=day)).strftime('%Y-%m-%d')
            for train in trains:
                cursor.execute("SELECT * FROM Journey WHERE train_id = %s AND journey_date = %s", (train['train_id'], journey_date))
                if not cursor.fetchone():
                    cursor.execute("INSERT INTO Journey (train_id, journey_date) VALUES (%s, %s)", (train['train_id'], journey_date))
                    
        today = datetime.now().strftime('%Y-%m-%d')
        cursor.execute("DELETE FROM Journey WHERE journey_date < %s", (today,))
        conn.commit()
    cursor.close()
    conn.close()

generate_journeys()

# ==========================================
# রাউটিং (Routes)
# ==========================================

@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM User WHERE username = %s AND password = %s", (username, password))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if user:
            session['user_id'] = user['user_id']
            session['role'] = user['role']
            session['full_name'] = user['full_name']
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid Credentials!', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        full_name = request.form['full_name']
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO User (username, password, full_name, role) VALUES (%s, %s, %s, 'passenger')", (username, password, full_name))
            conn.commit()
            flash('Registration Successful! Please Login.', 'success')
            return redirect(url_for('login'))
        except:
            conn.rollback()
            flash('Username already exists!', 'danger')
        finally:
            cursor.close()
            conn.close()
    return render_template('register.html')

@app.route('/dashboard', methods=['GET'])
def dashboard():
    if 'user_id' not in session: return redirect(url_for('login'))
    generate_journeys()
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT DISTINCT station_name FROM RouteStop")
    stations = cursor.fetchall()
    
    if session['role'] == 'admin':
        cursor.execute("SELECT t.ticket_id, t.pnr, t.passenger_name, t.total_fare FROM Ticket t WHERE t.status = 'confirmed'")
        booked_tickets = cursor.fetchall()
    else:
        booked_tickets = []
        
    cursor.close()
    conn.close()
    return render_template('dashboard.html', stations=stations, booked_tickets=booked_tickets)

@app.route('/search', methods=['POST'])
def search():
    if 'user_id' not in session: return redirect(url_for('login'))
    
    source = request.form['source']
    destination = request.form['destination']
    date = request.form['date']
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    query_trains = """
        SELECT DISTINCT t.train_id, t.train_name, t.train_number, t.departure_time, t.source_station
        FROM Train t
        JOIN RouteStop rs_start ON t.train_id = rs_start.train_id AND rs_start.station_name = %s
        JOIN RouteStop rs_end ON t.train_id = rs_end.train_id AND rs_end.station_name = %s
        JOIN Journey j ON t.train_id = j.train_id
        WHERE rs_start.stop_order != rs_end.stop_order
        AND j.journey_date = %s
    """
    cursor.execute(query_trains, (source, destination, date))
    trains = cursor.fetchall()
    
    for train in trains:
        query_classes = """
            SELECT class_type, fare, COUNT(seat_id) as available_seats
            FROM Seat 
            WHERE train_id = %s 
            AND seat_id NOT IN (
                SELECT seat_id FROM TicketSeat 
                WHERE is_active = TRUE 
                AND journey_id = (SELECT journey_id FROM Journey WHERE train_id = %s AND journey_date = %s)
            )
            GROUP BY class_type, fare
        """
        cursor.execute(query_classes, (train['train_id'], train['train_id'], date))
        train['classes'] = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('search_results.html', trains=trains, source=source, destination=destination, date=date)

@app.route('/book/<int:train_id>/<date>/<class_type>', methods=['GET', 'POST'])
def book(train_id, date, class_type):
    if 'user_id' not in session: return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT * FROM Train WHERE train_id = %s", (train_id,))
    train = cursor.fetchone()
    
    cursor.execute("SELECT journey_id FROM Journey WHERE train_id = %s AND journey_date = %s", (train_id, date))
    journey = cursor.fetchone()
    
    if not journey:
        flash('Journey not available for this date.', 'danger')
        return redirect(url_for('dashboard'))
        
    cursor.execute("""
        SELECT * FROM Seat 
        WHERE train_id = %s AND class_type = %s
        AND seat_id NOT IN (
            SELECT seat_id FROM TicketSeat WHERE journey_id = %s AND is_active = TRUE
        )
    """, (train_id, class_type, journey['journey_id']))
    seats = cursor.fetchall()
    
    cursor.close()
    conn.close()
    return render_template('book_ticket.html', train=train, seats=seats, journey_id=journey['journey_id'], class_type=class_type, date=date)

@app.route('/confirm_booking', methods=['POST'])
def confirm_booking():
    if 'user_id' not in session: return redirect(url_for('login'))
    
    journey_id = request.form['journey_id']
    seat_ids = request.form.getlist('seat_ids')
    name = request.form['name']
    
    if not seat_ids:
        flash('Please select at least one seat!', 'danger')
        return redirect(url_for('dashboard'))
        
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        total_fare = 0
        seat_fares = []
        
        for seat_id in seat_ids:
            cursor.execute("SELECT fare FROM Seat WHERE seat_id = %s", (seat_id,))
            fare = cursor.fetchone()['fare']
            seat_fares.append((seat_id, fare))
            total_fare += fare
            
        pnr = "PNR" + str(random.randint(10000, 99999))
        
        cursor.execute("INSERT INTO Ticket (pnr, user_id, journey_id, passenger_name, total_fare) VALUES (%s, %s, %s, %s, %s)", 
                       (pnr, session['user_id'], journey_id, name, total_fare))
        ticket_id = cursor.lastrowid
        
        for seat_id, fare in seat_fares:
            cursor.execute("INSERT INTO TicketSeat (ticket_id, seat_id, journey_id, fare) VALUES (%s, %s, %s, %s)", 
                           (ticket_id, seat_id, journey_id, fare))
            
        cursor.execute("INSERT INTO Payment (ticket_id, amount, method) VALUES (%s, %s, 'Card')", (ticket_id, total_fare))
        
        conn.commit()
        flash(f'{len(seat_ids)} Ticket(s) Booked Successfully! PNR: {pnr}', 'success')
    except Exception as e:
        conn.rollback()
        flash(f"Error: {str(e)}", 'danger')
    finally:
        cursor.close()
        conn.close()
    return redirect(url_for('dashboard'))

@app.route('/cancel/<int:ticket_id>', methods=['POST'])
def cancel(ticket_id):
    if 'user_id' not in session: 
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        cursor.execute("SELECT total_fare FROM Ticket WHERE ticket_id = %s", (ticket_id,))
        ticket = cursor.fetchone()
        
        if ticket:
            total_fare = float(ticket['total_fare'])
            refund_amount = total_fare * 0.80
            
            cursor.execute("UPDATE Ticket SET status = 'cancelled' WHERE ticket_id = %s", (ticket_id,))
            cursor.execute("UPDATE TicketSeat SET is_active = FALSE WHERE ticket_id = %s", (ticket_id,))
            cursor.execute("INSERT INTO Cancellation (ticket_id, refund_amount) VALUES (%s, %s)", (ticket_id, refund_amount))
            
            conn.commit()
            flash(f'Ticket Cancelled Successfully! Refund: {refund_amount} BDT', 'success')
        else:
            flash('Ticket not found!', 'danger')
            
    except Exception as e:
        conn.rollback()
        flash(f"Error: {str(e)}", 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('my_tickets'))

@app.route('/my_tickets')
def my_tickets():
    if 'user_id' not in session: return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT t.ticket_id, t.pnr, t.total_fare, t.status, tr.train_name, j.journey_date, t.passenger_name,
               GROUP_CONCAT(s.seat_number) as seat_numbers
        FROM Ticket t
        JOIN Journey j ON t.journey_id = j.journey_id
        JOIN Train tr ON j.train_id = tr.train_id
        JOIN TicketSeat ts ON t.ticket_id = ts.ticket_id
        JOIN Seat s ON ts.seat_id = s.seat_id
        WHERE t.user_id = %s AND ts.is_active = TRUE
        GROUP BY t.ticket_id
    """, (session['user_id'],))
    tickets = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('my_tickets.html', tickets=tickets)

# ==========================================
# রিভিউ ও রেটিং
# ==========================================
@app.route('/review/<int:train_id>', methods=['POST'])
def add_review(train_id):
    if 'user_id' not in session: return redirect(url_for('login'))
    
    rating = request.form['rating']
    comment = request.form['comment']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO Review (user_id, train_id, rating, comment) VALUES (%s, %s, %s, %s)",
                       (session['user_id'], train_id, rating, comment))
        conn.commit()
        flash('Thank you for your review!', 'success')
    except Exception as e:
        conn.rollback()
        flash(f"Error: {str(e)}", 'danger')
    finally:
        cursor.close()
        conn.close()
    return redirect(url_for('train_info', train_id=train_id))

# ==========================================
# ট্রেন ইনফরমেশন
# ==========================================
@app.route('/train_info/<int:train_id>')
def train_info(train_id):
    if 'user_id' not in session: return redirect(url_for('login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT * FROM Train WHERE train_id = %s", (train_id,))
    train = cursor.fetchone()
    
    cursor.execute("SELECT * FROM RouteStop WHERE train_id = %s ORDER BY stop_order", (train_id,))
    stops = cursor.fetchall()
    
    cursor.execute("""
        SELECT r.rating, r.comment, r.created_at, u.full_name 
        FROM Review r JOIN User u ON r.user_id = u.user_id
        WHERE r.train_id = %s ORDER BY r.created_at DESC
    """, (train_id,))
    reviews = cursor.fetchall()
    
    cursor.execute("SELECT AVG(rating) as avg_rating, COUNT(*) as total FROM Review WHERE train_id = %s", (train_id,))
    rating_info = cursor.fetchone()
    
    cursor.close()
    conn.close()
    return render_template('train_info.html', train=train, stops=stops, reviews=reviews, rating_info=rating_info)

# ==========================================
# অ্যাডমিন ড্যাশবোর্ড
# ==========================================
@app.route('/admin_dashboard')
def admin_dashboard():
    if 'user_id' not in session or session['role'] != 'admin':
        flash('Access Denied! Admin only.', 'danger')
        return redirect(url_for('dashboard'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT COUNT(*) as total FROM User")
    total_users = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(*) as total FROM Train")
    total_trains = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(*) as total FROM Ticket WHERE status = 'confirmed'")
    total_tickets = cursor.fetchone()['total']
    
    cursor.execute("SELECT IFNULL(SUM(total_fare), 0) as total FROM Ticket WHERE status = 'confirmed'")
    total_revenue = cursor.fetchone()['total']
    
    cursor.execute("SELECT * FROM Announcement ORDER BY created_at DESC")
    announcements = cursor.fetchall()
    
    cursor.close()
    conn.close()
    return render_template('admin_dashboard.html', total_users=total_users, total_trains=total_trains, total_tickets=total_tickets, total_revenue=total_revenue, announcements=announcements)

# ==========================================
# অ্যানাউন্সমেন্ট
# ==========================================
@app.route('/add_announcement', methods=['POST'])
def add_announcement():
    if 'user_id' not in session or session['role'] != 'admin':
        return redirect(url_for('dashboard'))
    
    title = request.form['title']
    message = request.form['message']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO Announcement (title, message) VALUES (%s, %s)", (title, message))
        conn.commit()
        flash('Announcement added!', 'success')
    except Exception as e:
        conn.rollback()
        flash(f"Error: {str(e)}", 'danger')
    finally:
        cursor.close()
        conn.close()
    return redirect(url_for('admin_dashboard'))

# ==========================================
# Terms ও Privacy
# ==========================================
@app.route('/terms')
def terms():
    return render_template('terms.html')

@app.route('/privacy')
def privacy():
    return render_template('privacy.html')

# ==========================================
# সত্যিকারের AI চ্যাটবট (Gemini API)
# ==========================================
@app.route('/chat')
def chat():
    if 'user_id' not in session: return redirect(url_for('login'))
    return render_template('chatbot.html')

@app.route('/chatbot', methods=['POST'])
def chatbot():
    user_message = request.json.get('message', '')
    
    system_prompt = """
    You are a helpful Railway System Assistant for Bangladesh Railway. 
    Answer the user's question politely in the same language they use (Bengali or English).
    Keep answers short, clear, and helpful. 
    If the user asks about booking, refund, or trains, give clear instructions.
    If you don't know something, say so politely.
    """
    
    if client is None:
        return jsonify({'response': 'The AI assistant is not configured. Set GEMINI_API_KEY to enable it.'})

    try:
        # 🚨 নতুন মডেল: gemini-3.8-flash
        response = client.models.generate_content(
            model="gemini-3.8-flash", 
            contents=f"{system_prompt}\n\nUser Question: {user_message}"
        )
        bot_reply = response.text
    except Exception as e:
        bot_reply = f"দুঃখিত, একটি সমস্যা হয়েছে: {str(e)}"
        print(f"Gemini Error: {e}")
        
    return jsonify({'response': bot_reply})

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)
