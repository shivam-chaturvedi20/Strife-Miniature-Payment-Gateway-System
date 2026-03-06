import grpc
import time
import json
import uuid
import bcrypt  # ✅ Secure password hashing
from concurrent import futures
from threading import Lock  # ✅ Lock for thread safety
from generated import payment_gateway_pb2, payment_gateway_pb2_grpc, bank_pb2, bank_pb2_grpc

# Load user and bank data (acts as a database)
USERS_DB_FILE = "users.json"
BANK_DB_FILE = "bank_data.json"
db_lock = Lock()  # ✅ Thread safety

def load_users():
    with open(USERS_DB_FILE, "r") as f:
        return json.load(f)

def save_users(data):
    with db_lock:
        with open(USERS_DB_FILE, "w") as f:
            json.dump(data, f, indent=4)

def load_bank_accounts():
    with open(BANK_DB_FILE, "r") as f:
        return json.load(f)

USERS_DB = load_users()
BANK_DB = load_bank_accounts()

# Constants
PORT = 50051
TOKEN_EXPIRY_TIME = 3600  # 1 hour token expiry

# Generate an authentication token
def generate_auth_token(username):
    token = str(uuid.uuid4())

    # ✅ Store token in users.json instead of a volatile dictionary
    for user in USERS_DB["users"]:
        if user["username"] == username:
            user["auth_token"] = token
            user["token_timestamp"] = time.time()
            save_users(USERS_DB)  # Persist token

    return token

# Verify authentication token
def is_authenticated(token):
    for user in USERS_DB["users"]:
        if "auth_token" in user and user["auth_token"] == token:
            if time.time() - user["token_timestamp"] < TOKEN_EXPIRY_TIME:
                return user["username"]
    return None

# Find user by username
def find_user(username):
    for user in USERS_DB["users"]:
        if user["username"] == username:
            return user
    return None

# ✅ Hash passwords before storing them
def hash_password(password):
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

# ✅ Verify hashed passwords
def verify_password(password, hashed_password):
    return bcrypt.checkpw(password.encode(), hashed_password.encode())

# Payment Gateway Service Implementation
class PaymentGatewayService(payment_gateway_pb2_grpc.PaymentGatewayServicer):
    def Register(self, request, context):
        """📝 Register a new user with a unique bank account."""
        username, password, account_number = request.username, request.password, request.account_number
        print(f"📝 Registration Attempt: {username}, Account: {account_number}")

        # Check if username already exists
        if find_user(username):
            return payment_gateway_pb2.RegisterResponse(success=False, message="Username already exists")

        # ✅ Check if the account number is already in use
        for user in USERS_DB["users"]:
            if user["account_number"] == account_number:
                return payment_gateway_pb2.RegisterResponse(success=False, message="Account number already in use")

        # ✅ Hash password before storing
        hashed_password = hash_password(password)

        # ✅ Store new user
        new_user = {
            "username": username,
            "password": hashed_password,
            "account_number": account_number,
            "balance": BANK_DB.get(account_number, {}).get("balance", 0.0)
        }
        USERS_DB["users"].append(new_user)
        save_users(USERS_DB)

        print(f"✅ Registration Successful: {username}")
        return payment_gateway_pb2.RegisterResponse(success=True, message="Registration successful")



    def Login(self, request, context):
        """🔐 Authenticate a user and return an auth token."""
        username, password = request.username, request.password
        print(f"🔑 Login Attempt: {username}")

        user = find_user(username)
        if user and verify_password(password, user["password"]):
            auth_token = generate_auth_token(username)
            print(f"✅ Login Successful for {username}")
            return payment_gateway_pb2.LoginResponse(success=True, message="Login successful", auth_token=auth_token)

        print("❌ Invalid Credentials")
        return payment_gateway_pb2.LoginResponse(success=False, message="Invalid credentials", auth_token="")

    def GetBalance(self, request, context):
        """💰 Retrieve account balance with authentication."""
        username = is_authenticated(request.auth_token)
        if not username:
            context.abort(grpc.StatusCode.UNAUTHENTICATED, "Invalid or expired token")

        user = find_user(username)
        if not user:
            context.abort(grpc.StatusCode.NOT_FOUND, "User not found")

        print(f"💰 Balance Check for {username}: {user['balance']}")
        return payment_gateway_pb2.BalanceResponse(success=True, message="Balance retrieved", balance=user["balance"])

    def ProcessPayment(self, request, context):
        """💸 Handle money transfers between users."""
        username = is_authenticated(request.auth_token)
        if not username:
            context.abort(grpc.StatusCode.UNAUTHENTICATED, "Invalid or expired token")

        from_user = find_user(username)
        to_user = find_user(request.to_account)
        amount = request.amount

        if not from_user:
            context.abort(grpc.StatusCode.NOT_FOUND, "Sender account not found")
        if not to_user:
            context.abort(grpc.StatusCode.NOT_FOUND, "Receiver account not found")
        if from_user["balance"] < amount:
            context.abort(grpc.StatusCode.FAILED_PRECONDITION, "Insufficient balance")

        # Deduct amount from sender and add to receiver
        from_user["balance"] -= amount
        to_user["balance"] += amount
        save_users(USERS_DB)  # Save updates to users.json

        print(f"💸 Payment Processed: {username} ➝ {request.to_account} (${amount})")
        return payment_gateway_pb2.PaymentResponse(success=True, message="Payment successful", transaction_id=str(uuid.uuid4()))

# Start the gRPC Server with SSL/TLS
def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))

    # Load SSL credentials
    with open("server.crt", "rb") as f:
        server_cert = f.read()
    with open("server.key", "rb") as f:
        server_key = f.read()
    with open("ca.crt", "rb") as f:
        ca_cert = f.read()

    server_credentials = grpc.ssl_server_credentials([(server_key, server_cert)], root_certificates=ca_cert, require_client_auth=False)
    payment_gateway_pb2_grpc.add_PaymentGatewayServicer_to_server(PaymentGatewayService(), server)

    server.add_secure_port(f"[::]:{PORT}", server_credentials)
    print(f"🚀 Secure Payment Gateway Server is running on port {PORT}")
    server.start()
    server.wait_for_termination()

if __name__ == "__main__":
    serve()
