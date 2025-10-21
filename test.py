import sqlite3

def add_multiple_students():
    conn = sqlite3.connect('study_group.db')
    c = conn.cursor()
    
    # List of your students - MODIFY THIS LIST
    students = [
        ("Akmal Brat", "@the_eng_teacher"),
        ("Jonibek", ""),  # No username, just name
    ]
    
    for name, username in students:
        try:
            c.execute('INSERT OR IGNORE INTO students (name, telegram_username) VALUES (?, ?)', 
                     (name, username))
            print(f"✅ Added: {name} ({username})")
        except Exception as e:
            print(f"❌ Failed to add {name}: {e}")
    
    conn.commit()
    conn.close()
    print(f"\n🎉 Successfully added {len(students)} students!")

# Run the function
add_multiple_students()