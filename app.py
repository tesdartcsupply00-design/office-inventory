import streamlit as st
import pandas as pd
from datetime import datetime
import io

# --- GOOGLE SHEETS CONFIGURATION ---
# TODO: Replace the URL below with your actual shared Google Sheet link!
GSHEET_URL = "https://docs.google.com/spreadsheets/d/1kgZWfYiH6sinXFKOFmM417UkkTAWwiw663I8WivvZNE/edit?usp=sharing"

def load_data_from_sheets():
    try:
        if "edit?usp=sharing" in GSHEET_URL or "/edit" in GSHEET_URL:
            csv_url = GSHEET_URL.split("/edit")[0] + "/gviz/tq?tqx=out:csv"
        else:
            csv_url = GSHEET_URL
        nocache_url = f"{csv_url}&nocache={datetime.now().timestamp()}"
        df = pd.read_csv(nocache_url)
        
        if 'purchase_price' in df.columns:
            df['purchase_price'] = pd.to_numeric(df['purchase_price'], errors='coerce').fillna(0.0)
        return df
    except Exception as e:
        st.error(f"Error connecting to Google Sheets: {e}")
        return pd.DataFrame()

# --- STREAMLIT UI ---
st.set_page_config(page_title="Online Office Inventory Tracker", layout="wide")
st.title("📦 Cloud Office Inventory Database")
st.markdown("Connected Live to Google Sheets")

try:
    from streamlit_gsheets import GSheetsConnection
    conn = st.connection("gsheets", type=GSheetsConnection)
    df = conn.read(spreadsheet=GSHEET_URL, ttl="0d")
except:
    df = load_data_from_sheets()

existing_items = sorted(list(df['item_name'].dropna().unique())) if not df.empty and 'item_name' in df.columns else []
existing_areas = sorted(list(df['area'].dropna().unique())) if not df.empty and 'area' in df.columns else []
existing_locations = sorted(list(df['location'].dropna().unique())) if not df.empty and 'location' in df.columns else []
existing_owners = sorted(list(df['owner'].dropna().unique())) if not df.empty and 'owner' in df.columns else []

# --- SIDEBAR FORM ---
st.sidebar.header("📝 Encode New Inventory")
with st.sidebar.form(key='inventory_form', clear_on_submit=True):
    item_name_sel = st.selectbox("Item Name (Select existing)", [""] + existing_items)
    item_name_txt = st.text_input("Or Type New Item Name")
    final_item_name = item_name_txt if item_name_txt else item_name_sel
    
    description = st.text_area("Description")
    quantity = st.number_input("Quantity to Encode", min_value=1, value=1, step=1)
    
    area_sel = st.selectbox("Area (Select existing)", [""] + existing_areas)
    area_txt = st.text_input("Or Type New Area")
    final_area = area_txt if area_txt else area_sel

    location_sel = st.selectbox("Location (Select existing)", [""] + existing_locations)
    location_txt = st.text_input("Or Type New Location")
    final_location = location_txt if location_txt else location_sel
    
    purchase_price = st.number_input("Purchase Price Per Unit (₱)", min_value=0.0, step=1.0, format="%.2f")
    
    owner_sel = st.selectbox("Owner/Custodian (Select existing)", [""] + existing_owners)
    owner_txt = st.text_input("Or Type New Owner")
    final_owner = owner_txt if owner_txt else owner_sel
    
    purchase_order = st.text_input("Purchase Order (PO) Number")
    remarks = st.text_area("Remarks")
    
    acquisition_date = st.date_input("Acquisition Date", datetime.now())
    
    submit_button = st.form_submit_button(label='Save to Google Sheets')

if submit_button:
    if final_item_name and final_area and final_location and final_owner:
        try:
            new_rows = []
            for _ in range(quantity):
                new_rows.append({
                    "item_name": final_item_name,
                    "description": description,
                    "area": final_area,
                    "location": final_location,
                    "purchase_price": float(purchase_price),
                    "owner": final_owner,
                    "purchase_order": purchase_order,
                    "remarks": remarks,
                    "acquisition_date": str(acquisition_date)
                })
            new_data_df = pd.DataFrame(new_rows)
            updated_df = pd.concat([df, new_data_df], ignore_index=True)
            
            conn.update(spreadsheet=GSHEET_URL, data=updated_df)
            st.sidebar.success(f"✔️ Successfully added {quantity} lines to Google Sheets!")
            st.rerun()
        except Exception as e:
            st.sidebar.error(f"Cloud connection active only when deployed. Error details: {e}")
    else:
        st.sidebar.error("❌ Please ensure all required fields are filled out.")

# --- DASHBOARD & INTERACTION ---
st.subheader("🔍 Real-time Inventory Dashboard")

if df.empty:
    st.info("The Google Sheet is currently empty or loading. Fill out the headers in your Sheet to initialize!")
else:
    # Row Deletion Accordion
    with st.expander("🗑️ Delete/Remove Line Items"):
        st.markdown("Select a row from the list below to remove it completely from the database.")
        df_with_index = df.copy()
        df_with_index['display_label'] = df_with_index.index.map(
            lambda i: f"Row {i+2}: {df_with_index.loc[i, 'item_name']} | PO: {df_with_index.loc[i, 'purchase_order'] if 'purchase_order' in df_with_index.columns else 'N/A'} | Owner: {df_with_index.loc[i, 'owner']}"
        )
        row_to_delete_label = st.selectbox("Select row to delete permanently:", df_with_index['display_label'])
        
        if st.button("Confirm Delete Item", type="primary"):
            selected_index = df_with_index[df_with_index['display_label'] == row_to_delete_label].index[0]
            updated_df = df.drop(index=selected_index).reset_index(drop=True)
            try:
                conn.update(spreadsheet=GSHEET_URL, data=updated_df)
                st.success("🗑️ Row successfully removed from Google Sheets!")
                st.rerun()
            except Exception as e:
                st.error(f"Could not update sheet on deletion: {e}")

    st.markdown("---")

    # Filtering Setup
    col1, col2, col3 = st.columns(3)
    with col1:
        search_area = st.selectbox("Filter by Area", ["All"] + list(df['area'].dropna().unique())) if 'area' in df.columns else ["All"]
    with col2:
        search_location = st.selectbox("Filter by Location", ["All"] + list(df['location'].dropna().unique())) if 'location' in df.columns else ["All"]
    with col3:
        search_owner = st.selectbox("Filter by Owner", ["All"] + list(df['owner'].dropna().unique())) if 'owner' in df.columns else ["All"]
        
    filtered_df = df.copy()
    if 'area' in filtered_df.columns and search_area != "All":
        filtered_df = filtered_df[filtered_df['area'] == search_area]
    if 'location' in filtered_df.columns and search_location != "All":
        filtered_df = filtered_df[filtered_df['location'] == search_location]
    if 'owner' in filtered_df.columns and search_owner != "All":
        filtered_df = filtered_df[filtered_df['owner'] == search_owner]
        
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
        filtered_df.to_excel(writer, index=False, sheet_name='Inventory Report')
    buffer.seek(0)
    
    st.download_button(
        label="📥 Extract Filtered Data to Local Excel (.xlsx)",
        data=buffer,
        file_name=f"cloud_extract_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    
    # Financial Table Layout
    st.dataframe(
        filtered_df, 
        use_container_width=True,
        column_config={
            "purchase_price": st.column_config.NumberColumn(
                "Purchase Price",
                help="The cost of the asset per unit in Philippine Pesos",
                format="₱%,.2f"
            )
        }
    )
    
    st.markdown("---")
    m1, m2 = st.columns(2)
    m1.metric("Total Line Items Tracked", len(filtered_df))
    if 'purchase_price' in filtered_df.columns:
        m2.metric("Total Cumulative Value", f"₱{filtered_df['purchase_price'].sum():,.2f}")