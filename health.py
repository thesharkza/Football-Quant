import platform
import streamlit as st

st.title("✅ ทดสอบระบบ")
st.write(f"Streamlit {st.__version__} · Python {platform.python_version()}")
st.write("ถ้าเห็นหน้านี้ แสดงว่า Streamlit Cloud และเครือข่ายของคุณปกติ")

_LOADED_AT = __import__("time").time()  # เวลาที่โหลดโมดูลนี้เสร็จ · app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)
