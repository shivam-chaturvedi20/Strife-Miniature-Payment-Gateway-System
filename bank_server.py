import grpc
import json
import time
import uuid
from concurrent import futures
from generated import bank_pb2, bank_pb2_grpc

# Load bank account data from a JSON file (acts as a database)
with open("bank_data.json", "r") as f:
    BANK_DB = json.load(f)

# Constants
PORT = 50052

# Lock for thread safety when updating balances
from threading import Lock
balance_lock = Lock()

class BankService(bank_pb2_grpc.BankServicer):
    def GetBalance(self, request, context):
        account_number = request.account_number

        # Check if account exists
        if account_number in BANK_DB:
            balance = BANK_DB[account_number]["balance"]
            return bank_pb2.BalanceResponse(
                success=True, message="Balance retrieved successfully", balance=balance
            )

        return bank_pb2.BalanceResponse(
            success=False, message="Account not found", balance=0.0
        )



    def ProcessPayment(self, request, context):
        from_account = request.from_account
        to_account = request.to_account
        amount = request.amount

        # Acquire lock to ensure thread safety
        with balance_lock:
            # Validate accounts
            if from_account not in BANK_DB or to_account not in BANK_DB:
                return bank_pb2.BankPaymentResponse(success=False, message="Invalid account(s)", transaction_id="")

            # Check if sender has enough balance
            if BANK_DB[from_account]["balance"] < amount:
                return bank_pb2.BankPaymentResponse(success=False, message="Insufficient funds", transaction_id="")

            # Perform transaction
            BANK_DB[from_account]["balance"] -= amount
            BANK_DB[to_account]["balance"] += amount

            transaction_id = str(uuid.uuid4())  # Generate a unique transaction ID

            try:
                # ✅ Save the updated bank data atomically
                with open("bank_data.json", "w") as f:
                    json.dump(BANK_DB, f, indent=4)

                # ✅ Also update `users.json`
                with open("users.json", "r") as f:
                    USERS_DB = json.load(f)

                for user in USERS_DB["users"]:
                    if user["account_number"] == from_account:
                        user["balance"] -= amount
                    if user["account_number"] == to_account:
                        user["balance"] += amount

                with open("users.json", "w") as f:
                    json.dump(USERS_DB, f, indent=4)

                print(f"✅ Transaction Successful: {from_account} → {to_account} | Amount: {amount}")

                return bank_pb2.BankPaymentResponse(success=True, message="Payment successful", transaction_id=transaction_id)

            except Exception as e:
                # Rollback in case of an error
                print(f"❌ Error saving data: {e}")
                BANK_DB[from_account]["balance"] += amount
                BANK_DB[to_account]["balance"] -= amount
                return bank_pb2.BankPaymentResponse(success=False, message="Transaction failed, rolled back", transaction_id="")




# Start the Bank Server
def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=5))
    bank_pb2_grpc.add_BankServicer_to_server(BankService(), server)

    server.add_insecure_port(f"[::]:{PORT}")
    print(f"Bank Server is running on port {PORT}")

    server.start()
    server.wait_for_termination()

if __name__ == "__main__":
    serve()
