import grpc
import json
import os
from generated import payment_gateway_pb2, payment_gateway_pb2_grpc

# Constants
PAYMENT_GATEWAY_ADDRESS = "localhost:50051"
TOKEN_FILE = "auth_token.json"  # ✅ Store authentication token persistently

class PaymentClient:
    def __init__(self):
        # Load SSL credentials
        with open("ca.crt", "rb") as f:
            ca_cert = f.read()

        creds = grpc.ssl_channel_credentials(root_certificates=ca_cert)
        self.channel = grpc.secure_channel(PAYMENT_GATEWAY_ADDRESS, creds)
        self.stub = payment_gateway_pb2_grpc.PaymentGatewayStub(self.channel)
        self.auth_token = self.load_auth_token()  # ✅ Load token if available

    def save_auth_token(self):
        """✅ Save auth token to a file for persistence."""
        if self.auth_token:
            with open(TOKEN_FILE, "w") as f:
                json.dump({"auth_token": self.auth_token}, f)

    def load_auth_token(self):
        """✅ Load auth token from file if available."""
        if os.path.exists(TOKEN_FILE):
            with open(TOKEN_FILE, "r") as f:
                data = json.load(f)
                return data.get("auth_token")
        return None

    def delete_auth_token(self):
        """✅ Delete auth token for logout."""
        if os.path.exists(TOKEN_FILE):
            os.remove(TOKEN_FILE)
        self.auth_token = None

    def register(self, username, password, account_number):
        """📝 Register a new user with a bank account."""
        request = payment_gateway_pb2.RegisterRequest(
            username=username, password=password, account_number=account_number
        )

        try:
            response = self.stub.Register(request)
            if response.success:
                print(f"[✅] Registration Successful! You can now login.")
            else:
                print(f"[❌] Registration Failed: {response.message}")

        except grpc.RpcError as e:
            print(f"[⚠️] gRPC Error: {e.code()} - {e.details()}")

    def login(self, username, password):
        """🔐 Login and store authentication token securely."""
        request = payment_gateway_pb2.LoginRequest(username=username, password=password)

        try:
            response = self.stub.Login(request)
            if response.success:
                self.auth_token = response.auth_token
                self.save_auth_token()  # ✅ Store token persistently
                print(f"[✅] Login Successful! Auth Token: {self.auth_token[:8]}... (hidden)")
            else:
                print(f"[❌] Login Failed: {response.message}")

        except grpc.RpcError as e:
            print(f"[⚠️] gRPC Error: {e.code()} - {e.details()}")

    def logout(self):
        """🚪 Logout and remove authentication token."""
        self.delete_auth_token()
        print("[👋] Logged out successfully.")

    def get_balance(self, account_number):
        """💰 Get account balance with authentication."""
        if not self.auth_token:
            print("[❌] You must login first!")
            return
        
        request = payment_gateway_pb2.BalanceRequest(auth_token=self.auth_token, account_number=account_number)

        try:
            response = self.stub.GetBalance(request)
            if response.success:
                print(f"[💰] Account Balance: ${response.balance}")
            else:
                print(f"[❌] Balance Request Failed: {response.message}")

        except grpc.RpcError as e:
            print(f"[⚠️] gRPC Error: {e.code()} - {e.details()}")

    def process_payment(self, from_account, to_account, amount):
        """💸 Process payment between accounts."""
        if not self.auth_token:
            print("[❌] You must login first!")
            return
        
        request = payment_gateway_pb2.PaymentRequest(
            auth_token=self.auth_token, from_account=from_account, to_account=to_account, amount=amount
        )

        try:
            response = self.stub.ProcessPayment(request)
            if response.success:
                print(f"[✅] Payment Successful! Transaction ID: {response.transaction_id}")
            else:
                print(f"[❌] Payment Failed: {response.message}")

        except grpc.RpcError as e:
            print(f"[⚠️] gRPC Error: {e.code()} - {e.details()}")

if __name__ == "__main__":
    client = PaymentClient()

    while True:
        print("\n--- Payment Client Menu ---")
        print("1. 📝 Register")
        print("2. 🔐 Login")
        print("3. 💰 Check Balance")
        print("4. 💸 Make Payment")
        print("5. 🚪 Logout")
        print("6. ❌ Exit")
        choice = input("Enter your choice: ")

        if choice == "1":
            username = input("👤 Enter username: ")
            password = input("🔑 Enter password: ")
            account_number = input("🏦 Enter bank account number: ")
            client.register(username, password, account_number)

        elif choice == "2":
            username = input("👤 Enter username: ")
            password = input("🔑 Enter password: ")
            client.login(username, password)

        elif choice == "3":
            account_number = input("🏦 Enter account number: ")
            client.get_balance(account_number)

        elif choice == "4":
            from_account = input("💳 Enter sender account number: ")
            to_account = input("🏦 Enter recipient account number: ")
            try:
                amount = float(input("💵 Enter amount: "))
                client.process_payment(from_account, to_account, amount)
            except ValueError:
                print("[❌] Invalid amount! Please enter a numeric value.")

        elif choice == "5":
            client.logout()

        elif choice == "6":
            print("👋 Exiting...")
            break

        else:
            print("[❌] Invalid choice! Please try again.")
