import os,httpx
from mcp.server.fastmcp import FastMCP
API=os.getenv("TWIGGY_API_URL","http://127.0.0.1:8000")
# Port 8001: the MCP default (8000) is already used by the commerce API.
mcp=FastMCP("Twiggy MCP",stateless_http=True,json_response=True,port=int(os.getenv("TWIGGY_MCP_PORT","8001")))
async def call(method,path,body=None):
    async with httpx.AsyncClient(base_url=API,timeout=20) as c:
        r=await c.request(method,path,json=body)
        if r.is_error:return {"error":r.text,"status_code":r.status_code}
        return r.json()
@mcp.tool()
async def search_restaurants(city:str="",cuisine:str="")->dict:
    """Find restaurants by city or cuisine."""
    params={k:v for k,v in {"city":city,"cuisine":cuisine}.items() if v}
    async with httpx.AsyncClient(base_url=API) as c:
        r=await c.get("/api/restaurants",params=params);r.raise_for_status();return r.json()
@mcp.tool()
async def get_restaurant_menu(restaurant_id:str)->dict:
    """Get a restaurant menu."""
    return await call("GET",f"/api/restaurants/{restaurant_id}/menu")
@mcp.tool()
async def search_menu(query:str="",vegetarian:bool=False,spicy:bool|None=None,max_price:float=0,allergies:str="",city:str="")->dict:
    """Search menu items with vegetarian, spice, price and allergen filters."""
    params={"q":query,"vegetarian":vegetarian}
    if spicy is not None:params["spicy"]=spicy
    if max_price>0:params["max_price"]=max_price
    if allergies:params["allergies"]=allergies
    if city:params["city"]=city
    async with httpx.AsyncClient(base_url=API) as c:
        r=await c.get("/api/menu/search",params=params);r.raise_for_status();return r.json()
@mcp.tool()
async def add_item_to_cart(user_id:str,item_id:str,quantity:int=1)->dict:
    """Add an item to a user's cart."""
    return await call("POST","/api/cart",{"user_id":user_id,"item_id":item_id,"quantity":quantity})
@mcp.tool()
async def view_cart(user_id:str)->dict:
    """View a user's cart."""
    return await call("GET",f"/api/cart/{user_id}")
@mcp.tool()
async def preview_checkout(user_id:str,budget:float=0,dietary:str="",allergies:str="")->dict:
    """Validate the cart and return a preview without placing an order."""
    return await call("POST","/api/checkout/preview",{"user_id":user_id,"budget":budget or None,"dietary":dietary or None,"allergies":[x.strip() for x in allergies.split(",") if x.strip()]})
@mcp.tool()
async def place_order(user_id:str,confirmed:bool,budget:float=0,dietary:str="",allergies:str="")->dict:
    """Place order only after explicit user confirmation and server-side checks."""
    return await call("POST","/api/orders",{"user_id":user_id,"confirmed":confirmed,"budget":budget or None,"dietary":dietary or None,"allergies":[x.strip() for x in allergies.split(",") if x.strip()]})
@mcp.tool()
async def track_order(order_id:str)->dict:
    """Get an order status."""
    return await call("GET",f"/api/orders/{order_id}/status")
if __name__=="__main__":mcp.run(transport="streamable-http")
