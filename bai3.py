'''
Phần 1: Báo cáo phân tích bài toán
1. Phân tích Input và Output
PUT /shipments/{shipment_id}:

Input: shipment_id (Path Parameter) và Request Body (ShipmentUpdate) gồm receiver_name (str), delivery_address (str).

Output (StandardResponse): JSON 6 trường. Thành công trả về statusCode: 200 và data chứa thông tin đơn hàng đã cập nhật. Thất bại (không tìm thấy ID) trả về statusCode: 404 và data: null.

2. Thuật toán xử lý tuần tự
Hàm Service (update_shipment_service):

SELECT tìm đơn hàng theo shipment_id. Nếu không thấy, ném lỗi 404.

Nếu có, gán đè receiver_name và delivery_address mới.

Bọc db.commit() và db.refresh() trong khối try...except. Nếu lỗi, gọi db.rollback() và ném lỗi 500. Trả về thực thể đã cập nhật.

Tầng API Controller:

Nhận kết nối db qua Depends(get_db).

Gọi hàm Service để xử lý logic.

Đóng gói kết quả trả về trong schema phản hồi 6 trường quy chuẩn.
'''

from datetime import datetime
from typing import Any, Optional
from fastapi import FastAPI, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session

DATABASE_URL = "mysql+pymysql://root:19112006@localhost:3306/connect_db"

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

class ShipmentModel(Base):
    __tablename__ = "shipments"

    id = Column(Integer, primary_key=True, index=True)
    tracking_code = Column(String(50), unique=True, nullable=False)
    receiver_name = Column(String(100), nullable=False)
    delivery_address = Column(String(255), nullable=False)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class ShipmentUpdate(BaseModel):
    receiver_name: str
    delivery_address: str

class ShipmentResponse(BaseModel):
    id: int
    tracking_code: str
    receiver_name: str
    delivery_address: str

    class Config:
        from_attributes = True

class StandardResponse(BaseModel):
    statusCode: int
    message: str
    error: Optional[str]
    data: Optional[Any]
    path: str
    timestamp: str

app = FastAPI()

def update_shipment_service(db: Session, shipment_id: int, shipment_update: ShipmentUpdate):
    shipment = db.query(ShipmentModel).filter(ShipmentModel.id == shipment_id).first()
    
    if not shipment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shipment not found"
        )
    
    shipment.receiver_name = shipment_update.receiver_name
    shipment.delivery_address = shipment_update.delivery_address
    
    try:
        db.commit()
        db.refresh(shipment)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Đã xảy ra sự cố cơ sở dữ liệu, tiến trình cập nhật thất bại"
        )
        
    return shipment

@app.put("/shipments/{shipment_id}", response_model=StandardResponse, status_code=status.HTTP_200_OK)
def update_shipment(
    shipment_id: int, 
    payload: ShipmentUpdate, 
    request: Request, 
    db: Session = Depends(get_db)
):
    try:
        updated_shipment = update_shipment_service(
            db=db, 
            shipment_id=shipment_id, 
            shipment_update=payload
        )
    except HTTPException as http_ex:
        return StandardResponse(
            statusCode=http_ex.status_code,
            message=http_ex.detail,
            error="Not Found" if http_ex.status_code == 404 else "Bad Request",
            data=None,
            path=request.url.path,
            timestamp=datetime.utcnow().isoformat() + "Z"
        )

    return StandardResponse(
        statusCode=200,
        message="Cập nhật đơn giao hàng thành công",
        error=None,
        data=ShipmentResponse.model_validate(updated_shipment),
        path=request.url.path,
        timestamp=datetime.utcnow().isoformat() + "Z"
    )