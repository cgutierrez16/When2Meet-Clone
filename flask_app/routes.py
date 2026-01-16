# Author: Prof. MM Ghassemi <ghassem3@msu.edu>
from flask import current_app as app
from flask import render_template, redirect, request, session, url_for, copy_current_request_context
from flask_socketio import SocketIO, emit, join_room, leave_room, close_room, rooms, disconnect
from .utils.database.database  import database
from werkzeug.datastructures   import ImmutableMultiDict
from pprint import pprint
import json
import random
import functools
from . import socketio
db = database()


#######################################################################################
# AUTHENTICATION RELATED
#######################################################################################
def login_required(func):
    @functools.wraps(func)
    def secure_function(*args, **kwargs):
        if "email" not in session:
            return redirect(url_for("login", next=request.url))
        return func(*args, **kwargs)
    return secure_function

def getUser():
    if 'email' not in session:
        return 'Unknown'
    try:
        return db.reversibleEncrypt('decrypt', session['email'])
    except Exception:
        return 'Unknown'
 
@app.context_processor
def inject_user():
    return dict(user=getUser())

@socketio.on('joined', namespace='/chat')
def joined(message):
    join_room('main')
    emit('status', {'msg': f"{message['email']} has entered the room."}, room='main')

@socketio.on('send_message', namespace='/chat')
def handle_message(data):
    emit('message', {'email': data['email'], 'msg': data['msg']}, room='main')

@socketio.on('left', namespace='/chat')
def handle_leave(data):
    emit('status', {'msg': f"{data['email']} has left the room."}, room='main')


@app.route('/login')
def login():
    next_url = request.args.get('next')
    return render_template('login.html', next=next_url)


@app.route('/logout')
def logout():
	session.pop('email', default=None)
	return redirect('/')

@app.route('/processlogin', methods=["POST"])
def processlogin():
    form_fields = {key: request.form.getlist(key)[0] for key in request.form.keys()}
    email = form_fields.get('email', '')
    password = form_fields.get('password', '')

    # Grab next from query string (preferred) or form
    next_url = request.args.get('next') or request.form.get('next')

    auth_result = db.authenticate(email=email, password=password)

    if auth_result.get('success') == 1:
        session.pop('login_failures', None)

        encrypted_email = db.reversibleEncrypt('encrypt', email)
        session['email'] = encrypted_email

        if 'role' in auth_result:
            session['role'] = auth_result['role']

        # If there was a "next" URL, go there; otherwise go home
        return redirect(next_url or '/')
    else:
        failures = session.get('login_failures', 0) + 1
        session['login_failures'] = failures

        # Re-render login page with error + failures, and preserve next
        return render_template(
            'login.html',
            login_error=auth_result.get('message', 'Invalid email or password'),
            failures=failures,
            next=next_url
        )
        
#######################################################################################
# SIGNUP SYSTEM
#######################################################################################

@app.route('/signup')
def signup():
    return render_template('signup.html')


@app.route('/processsignup', methods=["POST"])
def processsignup():
    form_fields = {key: request.form.getlist(key)[0] for key in request.form.keys()}
    email = form_fields.get('email', '')
    password = form_fields.get('password', '')
    role = "guest"   # default role for new users

    # Create user in DB
    result = db.createUser(email=email, password=password, role=role)

    if result.get('success') == 1:
        # Auto-login after signup
        encrypted_email = db.reversibleEncrypt('encrypt', email)
        session['email'] = encrypted_email
        session['role'] = role
        return redirect('/')

    else:
        # Render signup page again with error message
        return render_template(
            'signup.html',
            signup_error=result.get('message'),
            email=email
        )

@app.route("/event/create", methods=["GET", "POST"])
@login_required
def create_event():
    # Extract form fields
    name = request.form.get("event_name")
    start_date = request.form.get("start_date")
    end_date = request.form.get("end_date")
    start_time = request.form.get("start_time")
    end_time = request.form.get("end_time")
    invitees_raw = request.form.get("invitees", "")

    # Parse invitees into list
    invitees = [email.strip() for email in invitees_raw.split(",") if email.strip()]

    # Get creator email
    creator_email = db.reversibleEncrypt("decrypt", session["email"])

    # Create the event in your database
    result = db.createEvent(
        name=name,
        creator=creator_email,
        start_date=start_date,
        end_date=end_date,
        start_time=start_time,
        end_time=end_time,
        invitees=invitees,
    )

    # The database must return: {"success": 1, "event_id": 123}
    if result.get("success") != 1:
        return render_template("create_event.html", error=result.get("message", "Unknown error"))

    event_id = result["event_id"]

    # Auto-add creator to event participants
    db.addUserToEvent(event_id, creator_email)

    print(result)
    # Redirect to the Event Page
    return redirect(f"/event/{event_id}")



@app.route('/event/join')
@login_required
def join_event():
    email = getUser()

    # Look up events where this email was listed
    events = db.query(
        """
        SELECT e.*, u.email AS creator
        FROM event_participants ep
        JOIN events e ON ep.event_id = e.event_id
        JOIN users u ON e.creator_id = u.user_id
        WHERE ep.email = %s
        """,
        (email,)
    )

    return render_template("join_event.html", events=events)

def user_in_event(user_email, event_id):
    rows = db.query(
        "SELECT * FROM event_participants WHERE event_id = %s AND email = %s",
        (event_id, user_email)
    )
    return len(rows) > 0


@app.route('/event/save', methods=["POST"])
@login_required
def save_availability():
    data = request.json
    event_id = data['event_id']
    user_email = getUser()

    # Get user ID
    user_row = db.query("SELECT user_id FROM users WHERE email=%s", (user_email,))
    user_id = user_row[0]["user_id"]

    # Access control
    if not user_in_event(user_email, event_id):
        return {"success": 0, "msg": "Not authorized"}, 403

    # Insert or update
    db.query(
        """
        REPLACE INTO availability (event_id, user_id, date, time, status)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (event_id, user_id, data['date'], data['time'], data['status'])
    )

    return {"success": 1}

@app.route('/event/<int:event_id>')
@login_required
def event_page(event_id):

    import datetime

    user_email = getUser()

    # Access control
    if not user_in_event(user_email, event_id):
        return render_template("access_denied.html"), 403

    # Load event data
    event_rows = db.query("SELECT * FROM events WHERE event_id = %s", (event_id,))
    if not event_rows:
        return "Event not found", 404

    event = event_rows[0]

    # -------------------------------
    #  FIX START_TIME / END_TIME HERE
    # -------------------------------
    def normalize_time(value):
        """Ensure the value becomes a datetime.time object."""
        if isinstance(value, datetime.time):
            return value
        if isinstance(value, str):
            h, m = map(int, value.split(":"))
            return datetime.time(h, m)
        if isinstance(value, datetime.timedelta):
            total_seconds = int(value.total_seconds())
            h = total_seconds // 3600
            m = (total_seconds % 3600) // 60
            return datetime.time(h % 24, m)
        if isinstance(value, datetime.datetime):
            return value.time()
        return datetime.time(0, 0)

    event["start_time"] = normalize_time(event["start_time"])
    event["end_time"]   = normalize_time(event["end_time"])

    # -------------------------------
    # Convert date range into a list of dates
    # -------------------------------
    start = event['start_date']
    end = event['end_date']
    num_days = (end - start).days + 1
    days = [(start + datetime.timedelta(days=i)) for i in range(num_days)]

    # -------------------------------
    # Build time slots
    # -------------------------------
    def build_slots(start_time, end_time):
        slots = []
        cur = datetime.datetime.combine(datetime.date.today(), start_time)
        end_dt = datetime.datetime.combine(datetime.date.today(), end_time)
        while cur < end_dt:
            slots.append(cur.time().strftime("%H:%M"))
            cur += datetime.timedelta(minutes=30)
        return slots

    slots = build_slots(event['start_time'], event['end_time'])

    # -------------------------------
    # Load all users' availability for this event
    # -------------------------------
    availability = db.query(
        """
        SELECT user_id, date, time, status
        FROM availability
        WHERE event_id = %s
        """,
        (event_id,)
    )

    # Convert date/time objects into strings for JSON
    for row in availability:
        # Convert date → string
        date_val = row["date"]
        if isinstance(date_val, datetime.datetime) or isinstance(date_val, datetime.date):
            row["date"] = date_val.strftime("%Y-%m-%d")
        else:
            row["date"] = str(date_val)

        # Convert time → string
        time_val = row["time"]
        if isinstance(time_val, datetime.timedelta):
            total_seconds = int(time_val.total_seconds())
            h = total_seconds // 3600
            m = (total_seconds % 3600) // 60
            row["time"] = f"{h:02d}:{m:02d}"
        elif isinstance(time_val, datetime.datetime):
            row["time"] = time_val.time().strftime("%H:%M")
        elif isinstance(time_val, datetime.time):
            row["time"] = time_val.strftime("%H:%M")
        else:
            row["time"] = str(time_val)

    # -------------------------------
    # Calculate "Best Time to Meet"
    # -------------------------------
    slot_counts = {}
    for row in availability:
        key = (row["date"], row["time"])
        if key not in slot_counts:
            slot_counts[key] = {"available": 0, "unavailable": 0}
        if row["status"] == "available":
            slot_counts[key]["available"] += 1
        elif row["status"] == "unavailable":
            slot_counts[key]["unavailable"] += 1

    best_slot = None
    max_available = -1
    min_unavailable = float("inf")

    for key, counts in slot_counts.items():
        available = counts["available"]
        unavailable = counts["unavailable"]

        if available > max_available:
            best_slot = key
            max_available = available
            min_unavailable = unavailable
        elif available == max_available:
            if unavailable < min_unavailable:
                best_slot = key
                min_unavailable = unavailable
            elif unavailable == min_unavailable:
                if key < best_slot:
                    best_slot = key

    # Determine note to display
    if not availability:
        # No availability submitted at all
        note = None
        best_slot = None
    else:
        # Check if all slots are unavailable
        all_unavailable = all(
            counts["available"] == 0 and counts["unavailable"] > 0
            for counts in slot_counts.values()
        )
        if all_unavailable:
            note = "No one is currently available"
            # Pick earliest slot to display
            best_slot = (days[0].strftime("%Y-%m-%d"), slots[0])
        else:
            note = None

    # Prepare display strings for template
    if best_slot:
        best_date, best_time = best_slot
        best_datetime = datetime.datetime.strptime(f"{best_date} {best_time}", "%Y-%m-%d %H:%M")
        best_start = best_datetime.strftime("%A, %B %-d, %Y %-I:%M %p")
        best_end = (best_datetime + datetime.timedelta(minutes=30)).strftime("%-I:%M %p")
    else:
        best_date = best_start = best_end = None

    # -------------------------------
    # Render template
    # -------------------------------
    return render_template(
        "event_page.html",
        event=event,
        days=days,
        slots=slots,
        availability=availability,
        best_slot_date=best_date,
        best_slot_start=best_start,
        best_slot_end=best_end,
        best_slot_note=note,
    )



@app.route('/event/get_availability')
@login_required
def get_availability():
    event_id = request.args.get("event_id", type=int)
    if not event_id:
        return {"success": 0, "msg": "Missing event_id"}, 400

    availability = db.query(
        """
        SELECT date, time, status
        FROM availability
        WHERE event_id = %s
        """,
        (event_id,)
    )

    # make JSON serializable
    for row in availability:
        if hasattr(row["date"], "strftime"):
            row["date"] = row["date"].strftime("%Y-%m-%d")
        if hasattr(row["time"], "strftime"):
            row["time"] = row["time"].strftime("%H:%M")

    return jsonify(availability)



@app.route('/')
def home():
    return render_template('home.html')