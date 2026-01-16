import mysql.connector
import glob
import json
import csv
from io import StringIO
import itertools
import hashlib
import os
import cryptography
from cryptography.fernet import Fernet
from math import pow

class database:

    def __init__(self, purge = False):

        # Grab information from the configuration file
        self.database       = 'db'
        self.host           = '127.0.0.1'
        self.user           = 'master'
        self.port           = 3306
        self.password       = 'master'
        self.tables         = ['users', 'events', 'event_participants', 'availability']
        
        # NEW IN HW 3-----------------------------------------------------------------
        self.encryption     =  {   'oneway': {'salt' : b'averysaltysailortookalongwalkoffashortbridge',
                                                 'n' : int(pow(2,5)),
                                                 'r' : 9,
                                                 'p' : 1
                                             },
                                'reversible': { 'key' : '7pK_fnSKIjZKuv_Gwc--sZEMKn2zc8VvD6zS96XcNHE='}
                                }
        #-----------------------------------------------------------------------------

    def query(self, query = "SELECT * FROM users", parameters = None):

        cnx = mysql.connector.connect(host     = self.host,
                                      user     = self.user,
                                      password = self.password,
                                      port     = self.port,
                                      database = self.database,
                                      charset  = 'latin1'
                                     )


        if parameters is not None:
            cur = cnx.cursor(dictionary=True)
            cur.execute(query, parameters)
        else:
            cur = cnx.cursor(dictionary=True)
            cur.execute(query)

        # Fetch one result
        row = cur.fetchall()
        cnx.commit()

        if "INSERT" in query:
            cur.execute("SELECT LAST_INSERT_ID()")
            row = cur.fetchall()
            cnx.commit()
        cur.close()
        cnx.close()
        return row

    def createTables(self, purge=False, data_path = 'flask_app/database/'):
        ''' FILL ME IN WITH CODE THAT CREATES YOUR DATABASE TABLES.'''

        #should be in order or creation - this matters if you are using forign keys.
         
        if purge:
            for table in self.tables[::-1]:
                self.query(f"""DROP TABLE IF EXISTS {table}""")
            
        # Execute all SQL queries in the /database/create_tables directory.
        for table in self.tables:
            
            #Create each table using the .sql file in /database/create_tables directory.
            with open(data_path + f"create_tables/{table}.sql") as read_file:
                create_statement = read_file.read()
            self.query(create_statement)

            # Import the initial data
            try:
                params = []
                with open(data_path + f"initial_data/{table}.csv") as read_file:
                    scsv = read_file.read()            
                for row in csv.reader(StringIO(scsv), delimiter=','):
                    params.append(row)
            
                # Insert the data
                cols = params[0]; params = params[1:] 
                self.insertRows(table = table,  columns = cols, parameters = params)
            except:
                print('no initial data')

    def insertRows(self, table='table', columns=['x','y'], parameters=[['v11','v12'],['v21','v22']]):
        
        # Check if there are multiple rows present in the parameters
        has_multiple_rows = any(isinstance(el, list) for el in parameters)
        keys, values      = ','.join(columns), ','.join(['%s' for x in columns])
        
        # Construct the query we will execute to insert the row(s)
        query = f"""INSERT IGNORE INTO {table} ({keys}) VALUES """
        if has_multiple_rows:
            for p in parameters:
                query += f"""({values}),"""
            query     = query[:-1] 
            parameters = list(itertools.chain(*parameters))
        else:
            query += f"""({values}) """                      
        
        insert_id = self.query(query,parameters)[0]['LAST_INSERT_ID()']         
        return insert_id

#######################################################################################
# AUTHENTICATION RELATED
#######################################################################################
    def createUser(self, email='me@email.com', password='password', role='user'):
        existing = self.query(
            "SELECT * FROM users WHERE email = %s",
            (email,)
        )

        if len(existing) > 0:
            return {
                'success': 0,
                'message': 'User already exists',
                'email': email
            }

        encrypted_password = self.onewayEncrypt(password)

        try:
            # If you want to use insertRows:
            # insert_id = self.insertRows(
            #     table='users',
            #     columns=['email', 'password', 'role'],
            #     parameters=[[email, encrypted_password, role]]
            # )

            # Or use a direct INSERT with query():
            insert_result = self.query(
                """
                INSERT INTO users (email, password, role)
                VALUES (%s, %s, %s)
                """,
                (email, encrypted_password, role)
            )

            user_id = insert_result[0].get('LAST_INSERT_ID()', None)

            return {
                'success': 1,
                'message': 'User created successfully',
                'email': email,
                'role': role,
                'user_id': user_id
            }

        except Exception as e:
            return {
                'success': 0,
                'message': f'Error creating user: {e}',
                'email': email
            }

    def authenticate(self, email='me@email.com', password='password'):
        encrypted_password = self.onewayEncrypt(password)

        user_rows = self.query(
            """
            SELECT user_id, email, role FROM users
            WHERE email = %s AND password = %s
            """,
            (email, encrypted_password)
        )

        if len(user_rows) == 0:
            return {
                'success': 0,
                'message': 'Invalid email or password'
            }

        user = user_rows[0]
        return {
            'success': 1,
            'message': 'Authentication successful',
            'user_id': user.get('user_id'),
            'email': user.get('email'),
            'role': user.get('role')
        }

    def onewayEncrypt(self, string):
        encrypted_string = hashlib.scrypt(string.encode('utf-8'),
                                          salt = self.encryption['oneway']['salt'],
                                          n    = self.encryption['oneway']['n'],
                                          r    = self.encryption['oneway']['r'],
                                          p    = self.encryption['oneway']['p']
                                          ).hex()
        return encrypted_string


    def reversibleEncrypt(self, type, message):
        fernet = Fernet(self.encryption['reversible']['key'])
        
        if type == 'encrypt':
            message = fernet.encrypt(message.encode())
        elif type == 'decrypt':
            message = fernet.decrypt(message).decode()

        return message


    
    def createEvent(self, name, creator, start_date, end_date, start_time, end_time, invitees=[]):
        try:
        # Insert event
            insert_result = self.query(
                """
                INSERT INTO events (name, creator_id, start_date, end_date, start_time, end_time)
                VALUES (%s,
                    (SELECT user_id FROM users WHERE email=%s),
                    %s, %s, %s, %s
                )
                """,
                (name, creator, start_date, end_date, start_time, end_time)
            )
        
            event_id = insert_result[0].get("LAST_INSERT_ID()")

        # Insert invitees into event_participants
            for email in invitees:
                self.addUserToEvent(event_id, email)

            return {"success": 1, "event_id": event_id}
    
        except Exception as e:
            return {"success": 0, "message": str(e)}

        
    def addUserToEvent(self, event_id, email):
        try:
            self.query(
                """
                INSERT IGNORE INTO event_participants (event_id, email)
                VALUES (%s, %s)
                """,
                (event_id, email)
            )
        except Exception as e:
            print(f"Error adding user to event: {e}")

        
    def getEventById(self, event_id):
        rows = self.query(
            "SELECT * FROM events WHERE event_id = %s",
            (event_id,)
        )
        if not rows:
            return None

        event = rows[0]

        # Get invitees
        invitees = self.query(
            "SELECT email FROM event_participants WHERE event_id = %s",
            (event_id,)
        )
        event["invitees"] = [r["email"] for r in invitees]

        # Build days list
        import datetime
        start = event["start_date"]
        end = event["end_date"]
        num_days = (end - start).days + 1
        event["days"] = [(start + datetime.timedelta(days=i)) for i in range(num_days)]

        # Build 30-minute slots
        def build_slots(start_time, end_time):
            slots = []
            cur = datetime.datetime.combine(datetime.date.today(), start_time)
            end_dt = datetime.datetime.combine(datetime.date.today(), end_time)
            while cur < end_dt:
                slots.append(cur.time().strftime("%H:%M"))
                cur += datetime.timedelta(minutes=30)
            return slots

        event["slots"] = build_slots(event["start_time"], event["end_time"])

        return event



    def execute_query(self, query, params=None):
        self.query(query, params)

    def fetch_all(self, query, params=None):
        return self.query(query, params)
