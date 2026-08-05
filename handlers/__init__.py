"""
handlers/__init__.py — Barcha routerlarni bitta main_router ostida
birlashtiradi, shunda main.py faqat bitta routerni ulaydi.
"""
from aiogram import Router

from . import user, group, admin

main_router = Router()
main_router.include_router(user.router)
main_router.include_router(group.router)
main_router.include_router(admin.router)
