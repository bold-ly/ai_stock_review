from datetime import datetime, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware

from security import verify_password,get_password_hash

from my_config import ALGORITHM,ACCESS_TOKEN_EXPIRE_MINUTES,SECRET_KEY

from data_util import get_pg_user, create_pg_user

from web3_util import get_maker_addr,get_select_contract_dicts,get_w3_dicts,get_contract_dicts,\
                        get_tx_status,send_erc,get_txls,create_handle_txl,get_tokens_set,\
                        get_chain_dicts,get_from_tx_arg,get_balance

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

app = FastAPI(title='bridge',description='bridge api')

class Token(BaseModel):
    access_token: str
    token_type: str

class User(BaseModel):
    name: Optional[str] = None
    password: Optional[str] = None
    is_active: Optional[bool] = True
    note: Optional[str] = None

class UserGet(BaseModel):
    name: str

def create_user(user_dict):
    name = user_dict['name']
    if not get_pg_user(name):
        if user_dict.get('password',None):
            user_dict['password']=get_password_hash(user_dict['password'])
            create_pg_user(user_dict)
            return get_pg_user(name)
    else:
        return

def get_user(name):
    user_dict = get_pg_user(name)
    if not user_dict:
        return {}
    return User(**user_dict)

def authenticate_user(name: str, password: str):
    user = get_user(name)
    print(user)
    if not user:
        return False
    if not verify_password(password, user.password):
        return False
    return user

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        #jwt decode 内置校验exp
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        print('payload',payload)
        name: str = payload.get("sub")
        if name is None:
            raise credentials_exception
        # token_data = TokenData(username=phone)
    except JWTError:
        raise credentials_exception
    user = get_user(name)
    if user is None:
        raise credentials_exception
    return user

async def get_current_active_user(current_user: User = Depends(get_current_user)):
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user

@app.post("/token", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends()):
    print(form_data.username,form_data.password)
    user = authenticate_user(form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=int(ACCESS_TOKEN_EXPIRE_MINUTES))
    access_token = create_access_token(
        data={"sub": user.name}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/users/me/", response_model=User)
async def read_users_me(current_user: User = Depends(get_current_active_user)):
    return current_user

@app.get("/users/me/items/")
async def read_own_items(current_user: User = Depends(get_current_active_user)):
    return [{"item_id": "Foo", "owner": current_user.name}]

origins = [
    "http://localhost",
    "http://localhost:8000",
    "http://localhost:9090",
    "http://127.0.0.1",
    "http://127.0.0.1:8000",
    "http://47.243.67.168",
    "http://192.168.1.76:9090",
    "*",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    # Credentials (Authorization headers, Cookies, etc)
    allow_credentials=True,
    # Specific HTTP methods (POST, PUT) or all of them with the wildcard "*".
    allow_methods=["*"],
    # Specific HTTP headers or all of them with the wildcard "*".
    allow_headers=["*"],
)

@app.post("/get_user")
async def fast_get_user(user_get: UserGet):
    user_dict = user_get.dict(exclude_unset=True)
    user = get_user(user_dict['name'])
    return user

@app.post("/create_user")
async def fast_create_user(user_create: User):
    user_dict = user_create.dict(exclude_unset=True)
    user = create_user(user_dict)
    return user
