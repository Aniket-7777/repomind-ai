from app.core.supabase_client import get_supabase_admin_client


def main():
    print("Connecting to Supabase...")

    client = get_supabase_admin_client()

    print("Supabase SDK client created successfully.")

    response = client.table("code_chunks").select("id").limit(1).execute()

    print("Database table access successful.")
    print("Rows returned:", len(response.data))


if __name__ == "__main__":
    main()
