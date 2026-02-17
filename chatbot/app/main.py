"""
Car Dealership Chatbot with FastAPI, Gemini, and SQL
Analyzes vehicle inventory and answers queries about safety, features, mileage, etc.
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import sqlite3
import pandas as pd
import requests
import google.generativeai as genai
from typing import Optional, List, Dict
import json
import re
from datetime import datetime
import os

# Initialize FastAPI
app = FastAPI(title="Car Dealership Chatbot", version="1.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure Gemini
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-2.5-flash')

# Database path
DB_PATH = "dealership_inventory.db"
FEED_URL = "https://fusz-feed.altecdesign.com/google_vla_LouFuszKia.txt"

# Vehicle knowledge base for safety ratings and features
VEHICLE_KNOWLEDGE = """
VEHICLE SAFETY & FEATURES KNOWLEDGE BASE:

SAFETY RATINGS (IIHS & NHTSA):
- Kia Sorento: Top Safety Pick+, 5-star overall rating, excellent crash test scores
- Kia Carnival: Top Safety Pick, 5-star overall, best-in-class minivan safety
- Kia Niro: Top Safety Pick, excellent small SUV safety ratings

STANDARD SAFETY FEATURES BY KIA:
- Forward Collision-Avoidance Assist (FCA)
- Lane Keeping Assist (LKA)
- Blind-Spot Collision-Avoidance Assist (BCA)
- Rear Cross-Traffic Collision-Avoidance (RCCA)
- Safe Exit Warning
- Driver Attention Warning

SEATING & CARGO CAPACITY:
- Kia Sorento: 3 rows, 7 passengers, 75.5 cu ft cargo (seats down)
- Kia Carnival: 3 rows, 7-8 passengers, 145.1 cu ft cargo (minivan)
- Kia Niro: 2 rows, 5 passengers, 63.7 cu ft cargo
- Kia Sportage: 2 rows, 5 passengers, 74.1 cu ft cargo
- Kia Telluride: 3 rows, 7-8 passengers, 87 cu ft cargo

DRIVETRAIN CONFIGURATIONS:
- FWD: Front-Wheel Drive (better fuel economy)
- AWD: All-Wheel Drive (better traction, winter capability)
- 4WD: Four-Wheel Drive (off-road capability)

FUEL ECONOMY RANGES:
- Hybrid/PHEV: 30-50+ MPG combined
- Gas SUV: 22-28 MPG combined
- Gas Sedan: 28-35 MPG combined
- Electric: 250-300+ miles range
"""


class ChatRequest(BaseModel):
    message: str
    conversation_history: Optional[List[Dict[str, str]]] = []


class ChatResponse(BaseModel):
    response: str
    vehicles: Optional[List[Dict]] = []
    sql_query: Optional[str] = None


def initialize_database():
    """Fetch feed data and create SQLite database"""
    try:
        print(f"Fetching inventory feed from {FEED_URL}...")
        
        # Add proper headers to avoid 406 error
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/plain, text/html, application/xhtml+xml, application/xml;q=0.9, */*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        }
        
        response = requests.get(FEED_URL, headers=headers, timeout=30)
        response.raise_for_status()
        
        # Save to temporary file
        with open("temp_feed.txt", "w", encoding="utf-8") as f:
            f.write(response.text)
        
        # Read CSV with tab delimiter
        try:
            df = pd.read_csv("temp_feed.txt", sep="\t", low_memory=False)
        except Exception as e:
            print(f"Error parsing TSV, trying with comma separator: {e}")
            df = pd.read_csv("temp_feed.txt", sep=",", low_memory=False)
        
        print(f"Loaded {len(df)} vehicles from feed")
        print(f"Columns: {list(df.columns)[:10]}...")  # Show first 10 columns
        
        # Clean and prepare data
        df = df.fillna("")
        
        # Ensure numeric columns are properly formatted
        if 'price' in df.columns:
            df['price'] = df['price'].astype(str)
        if 'mileage' in df.columns:
            df['mileage'] = df['mileage'].astype(str)
        
        # Create SQLite database
        conn = sqlite3.connect(DB_PATH)
        df.to_sql("inventory", conn, if_exists="replace", index=False)
        
        # Create indexes for better query performance
        cursor = conn.cursor()
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_brand ON inventory(brand)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_model ON inventory(model)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_year ON inventory(year)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_price ON inventory(price)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_body_style ON inventory(body_style)")
        
        conn.commit()
        conn.close()
        
        print("Database initialized successfully!")
        return True
        
    except Exception as e:
        print(f"Error initializing database: {str(e)}")
        print("Attempting to create sample database from provided data...")
        return create_sample_database()


def create_sample_database():
    """Create database from sample data if feed fails"""
    try:
        sample_data = """google_product_category\tvehicle_fulfillment\ttitle\tVIN\tid\tstore_code\timage_link\tadditional_image_link\tlink_template\tlink\tprice\tvehicle_msrp\tcondition\tcertified_pre-owned\tbrand\tmodel\ttrim\tyear\tmileage\tcolor\tvehicle_option\tbody_style\tengine\tdescription\tcustom_label_1\tcustom_label_2\tcustom_label_3\tcustom_label_4\tcustom_label_0
916\tin_store:1265966\t2025 Kia Sorento Plug-in Hybrid\tKNDRJDJH1S5320918\tK25H025\t1265966\thttps://vehicle-images.dealerinspire.com/8558-110005284/thumbnails/large/KNDRJDJH1S5320918/bc8648279d36136e06d7d52b1d33cb14.jpg\t\thttps://www.kia.fusz.com/inventory/KNDRJDJH1S5320918/{store_code}\thttps://www.kia.fusz.com/inventory/KNDRJDJH1S5320918\t47090 USD\t49590 USD\tNew\t0\tKia\tSorento Plug-in Hybrid\tEX\t2025\t11 Miles\tSteel Gray\tAdaptive Cruise Control,Back-Up Camera,Blind Spot Collision Warning,Lane Keep Assist,Driver Knee Airbag\tsuv\thybrid\t2025 Kia Sorento Plug-In Hybrid EX Steel Gray 1.6L I4 DGI Hybrid Turbocharged DOHC 16V LEV3-SULEV30 AWD 6-Speed Automatic\t2025\tKia\tSorento Plug-in Hybrid\t1025 N. Lindbergh Blvd St. Louis, MO 63132\t432
916\tin_store:1265966\t2025 Kia Carnival MPV\tKNDNE5K37S6479769\tK25M091\t1265966\thttps://vehicle-images.dealerinspire.com/cd9e-110005284/thumbnails/large/KNDNE5K37S6479769/74ca59bc8e0e9b95c90e6e121b72c25d.jpg\t\thttps://www.kia.fusz.com/inventory/KNDNE5K37S6479769/{store_code}\thttps://www.kia.fusz.com/inventory/KNDNE5K37S6479769\t48285 USD\t51285 USD\tNew\t0\tKia\tCarnival MPV\tSX\t2025\t20 Miles\tIvory Silver\tAdaptive Cruise Control,Back-Up Camera,Blind-Spot Collision-Avoidance,Lane Keeping Assist,Rear Cross-Traffic Collision Avoidance\tminivan\tgasoline\t18/26 City/Highway MPG 2025 Kia Carnival SX Ivory Silver V6 FWD 8-Speed Automatic\t2025\tKia\tCarnival MPV\t1025 N. Lindbergh Blvd St. Louis, MO 63132\t322
916\tin_store:1265966\t2025 Kia Niro\tKNDCR3LE8S5276735\tK25G033\t1265966\thttps://vehicle-images.dealerinspire.com/f363-110005284/thumbnails/large/KNDCR3LE8S5276735/sample.jpg\t\thttps://www.kia.fusz.com/inventory/KNDCR3LE8S5276735/{store_code}\thttps://www.kia.fusz.com/inventory/KNDCR3LE8S5276735\t32500 USD\t34500 USD\tNew\t0\tKia\tNiro\tEX\t2025\t8 Miles\tBlue\tAdaptive Cruise Control,Back-Up Camera,Lane Keep Assist\tsuv\thybrid\t2025 Kia Niro EX Hybrid\t2025\tKia\tNiro\t1025 N. Lindbergh Blvd St. Louis, MO 63132\t156"""
        
        # Save sample data
        with open("temp_feed.txt", "w", encoding="utf-8") as f:
            f.write(sample_data)
        
        # Read and process
        df = pd.read_csv("temp_feed.txt", sep="\t", low_memory=False)
        df = df.fillna("")
        
        print(f"Created sample database with {len(df)} vehicles")
        
        # Create SQLite database
        conn = sqlite3.connect(DB_PATH)
        df.to_sql("inventory", conn, if_exists="replace", index=False)
        
        # Create indexes
        cursor = conn.cursor()
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_brand ON inventory(brand)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_model ON inventory(model)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_year ON inventory(year)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_price ON inventory(price)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_body_style ON inventory(body_style)")
        
        conn.commit()
        conn.close()
        
        print("Sample database created successfully!")
        return True
        
    except Exception as e:
        print(f"Error creating sample database: {str(e)}")
        return False


def get_table_schema():
    """Get the database schema for context"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("PRAGMA table_info(inventory)")
    columns = cursor.fetchall()
    
    schema = "TABLE: inventory\nCOLUMNS:\n"
    for col in columns:
        schema += f"- {col[1]} ({col[2]})\n"
    
    conn.close()
    return schema


def execute_sql_query(query: str) -> List[Dict]:
    """Execute SQL query and return results"""
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute(query)
        rows = cursor.fetchall()
        
        results = [dict(row) for row in rows]
        conn.close()
        
        return results
        
    except Exception as e:
        print(f"SQL Error: {str(e)}")
        return []


def generate_sql_query(user_message: str, schema: str) -> str:
    """Use Gemini to generate SQL query from natural language"""
    
    prompt = f"""You are a SQL expert for a car dealership database. Generate a SQL query based on the user's request.

DATABASE SCHEMA:
{schema}

IMPORTANT COLUMN MAPPINGS:
- price: stored as "XXXXX USD" string, use CAST(REPLACE(price, ' USD', '') AS INTEGER) for comparisons
- mileage: stored as "XX Miles" string, use CAST(REPLACE(mileage, ' Miles', '') AS INTEGER)
- year: integer year
- brand: manufacturer name (Kia, etc.)
- model: vehicle model name
- body_style: suv, sedan, minivan, truck, etc.
- engine: engine type (hybrid, gasoline, electric)
- color: exterior color
- condition: New or Used
- trim: trim level (EX, SX, LX, etc.)

QUERY RULES:
1. Always use SELECT * FROM inventory for vehicle searches
2. For price ranges, use: WHERE CAST(REPLACE(price, ' USD', '') AS INTEGER) BETWEEN min AND max
3. For mileage, use: WHERE CAST(REPLACE(mileage, ' Miles', '') AS INTEGER) < value
4. For body style, use: WHERE LOWER(body_style) = 'suv' (or sedan, minivan, etc.)
5. For fuel type, use: WHERE LOWER(engine) LIKE '%hybrid%' or '%electric%' or '%gasoline%'
6. Always add: ORDER BY CAST(REPLACE(price, ' USD', '') AS INTEGER) ASC LIMIT 10
7. Use LIKE with wildcards for flexible matching: WHERE model LIKE '%Sorento%'

USER REQUEST: {user_message}

Generate ONLY the SQL query, no explanations. The query should return the most relevant vehicles."""

    try:
        response = model.generate_content(prompt)
        sql_query = response.text.strip()
        
        # Clean up the query
        sql_query = sql_query.replace("```sql", "").replace("```", "").strip()
        
        # Ensure it's a SELECT query for safety
        if not sql_query.upper().startswith("SELECT"):
            return "SELECT * FROM inventory LIMIT 10"
        
        return sql_query
        
    except Exception as e:
        print(f"Error generating SQL: {str(e)}")
        return "SELECT * FROM inventory LIMIT 10"


def generate_response(user_message: str, vehicles: List[Dict], sql_query: str) -> str:
    """Generate natural language response using Gemini"""
    
    vehicle_summary = ""
    if vehicles:
        vehicle_summary = f"\n\nFOUND {len(vehicles)} MATCHING VEHICLES:\n"
        for i, v in enumerate(vehicles[:5], 1):
            vehicle_summary += f"{i}. {v.get('year', '')} {v.get('brand', '')} {v.get('model', '')} {v.get('trim', '')} - {v.get('price', '')}, {v.get('mileage', '')}\n"
    
    prompt = f"""You are a knowledgeable car dealership assistant. Respond to the customer's query using the information provided.

{VEHICLE_KNOWLEDGE}

CUSTOMER QUERY: {user_message}

SQL QUERY USED: {sql_query}
{vehicle_summary}

Provide a helpful, friendly response that:
1. Directly answers their question about safety, features, mileage, seating, price, power, or drivetrain
2. Highlights the best matches from the inventory
3. Mentions relevant safety ratings and features from the knowledge base
4. Suggests 2-3 specific vehicles that meet their needs
5. Keeps the response concise (3-4 paragraphs maximum)

Be enthusiastic but professional. Focus on value and safety."""

    try:
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        return f"I found {len(vehicles)} vehicles that match your criteria. Please let me know if you'd like more details about any of them!"


@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    print("Initializing database...")
    initialize_database()


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "online",
        "service": "Car Dealership Chatbot",
        "version": "1.0.0"
    }


@app.post("/refresh-inventory")
async def refresh_inventory():
    """Manually refresh the inventory database"""
    success = initialize_database()
    if success:
        return {"status": "success", "message": "Inventory refreshed successfully"}
    else:
        raise HTTPException(status_code=500, detail="Failed to refresh inventory")


@app.get("/inventory-stats")
async def inventory_stats():
    """Get inventory statistics"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM inventory")
        total = cursor.fetchone()[0]
        
        cursor.execute("SELECT brand, COUNT(*) as count FROM inventory GROUP BY brand")
        brands = dict(cursor.fetchall())
        
        cursor.execute("SELECT body_style, COUNT(*) as count FROM inventory GROUP BY body_style")
        body_styles = dict(cursor.fetchall())
        
        conn.close()
        
        return {
            "total_vehicles": total,
            "brands": brands,
            "body_styles": body_styles
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Main chat endpoint"""
    try:
        # Get database schema
        schema = get_table_schema()
        
        # Generate SQL query from user message
        sql_query = generate_sql_query(request.message, schema)
        print(f"Generated SQL: {sql_query}")
        
        # Execute query
        vehicles = execute_sql_query(sql_query)
        print(f"Found {len(vehicles)} vehicles")
        
        # Generate natural language response
        response_text = generate_response(request.message, vehicles, sql_query)
        
        # Return top 5 vehicles for display
        return ChatResponse(
            response=response_text,
            vehicles=vehicles[:5] if vehicles else [],
            sql_query=sql_query
        )
        
    except Exception as e:
        print(f"Chat error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/search")
async def search_vehicles(
    brand: Optional[str] = None,
    model: Optional[str] = None,
    max_price: Optional[int] = None,
    body_style: Optional[str] = None,
    year: Optional[int] = None
):
    """Direct search endpoint with filters"""
    try:
        query = "SELECT * FROM inventory WHERE 1=1"
        
        if brand:
            query += f" AND LOWER(brand) = '{brand.lower()}'"
        if model:
            query += f" AND LOWER(model) LIKE '%{model.lower()}%'"
        if max_price:
            query += f" AND CAST(REPLACE(price, ' USD', '') AS INTEGER) <= {max_price}"
        if body_style:
            query += f" AND LOWER(body_style) = '{body_style.lower()}'"
        if year:
            query += f" AND year = {year}"
        
        query += " ORDER BY CAST(REPLACE(price, ' USD', '') AS INTEGER) ASC LIMIT 20"
        
        vehicles = execute_sql_query(query)
        
        return {
            "count": len(vehicles),
            "vehicles": vehicles
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    
    print("Starting Car Dealership Chatbot API...")
    print("Make sure to set GEMINI_API_KEY environment variable!")
    
    # Initialize database
    initialize_database()
    
    # Run server
    uvicorn.run(app, host="0.0.0.0", port=8001)