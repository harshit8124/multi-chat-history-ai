from fastapi import APIRouter

router = APIRouter()

@router.get('/router')
def router_home():
    print("router_page")