# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request
from odoo.osv import expression


class ServiceOrderController(http.Controller):

    # ------------------------------------------------------------------
    # Helper → domain = all products with “Peut être vendu” checked
    # ------------------------------------------------------------------
    def _get_service_order_domain(self, search=""):
        domain = [
            ("sale_ok", "=", True),
            ("name", "in", ["gasoil", "ssp"]),   # ← only these two
        ]
        for token in search.split():
            sub = expression.OR([
                [("name", "ilike", token)],
                [("default_code", "ilike", token)],
            ])
            domain = expression.AND([domain, sub])
        return domain
    
    # ------------------------------------------------------------------
    # GET  /station-service-order
    # ------------------------------------------------------------------
    @http.route("/station-service-order",
                type="http", auth="public", website=True)
    def service_order_form(self, **kwargs):
        search = kwargs.get("search", "")
        products = request.env["product.product"].sudo().search(
            self._get_service_order_domain(search), order="name asc")
        partner = (request.env.user.partner_id
                   if not request.env.user._is_public() else False)
        return request.render(
            "portal_service_order.service_order_template",
            {"products": products,
             "partner": partner,
             "search": search,
             "request": request})          # csrf_token() needs this

    # ------------------------------------------------------------------
    # POST  /station-service-order/submit
    # ------------------------------------------------------------------
    @http.route("/station-service-order/submit",
                type="http", auth="public", website=True, methods=["POST"])
    def service_order_submit(self, **post):
        try:
            # ----------------------------------------------------------
            # 1. Collect table rows  →  (product_id, qty)
            # ----------------------------------------------------------
            prod_ids  = request.httprequest.form.getlist("product_id")
            prod_qtys = request.httprequest.form.getlist("product_qty")

            lines = [(int(pid), int(qty or 1))
                     for pid, qty in zip(prod_ids, prod_qtys) if pid]

            if not lines:
                raise ValueError("Please choose at least one product.")

            product_ids_int = [pid for pid, _ in lines]   # Many2many list

            # ----------------------------------------------------------
            # 2. Create Service Order
            # ----------------------------------------------------------
            service_vals = {
                "description": post.get("description"),
                "preferred_date": post.get("preferred_date"),
                "product_ids": [(6, 0, product_ids_int)],
                "customer_id": (
                    request.env.user.partner_id.id
                    if not request.env.user._is_public()
                    else request.env.ref("base.public_partner").id),
            }
            srv = request.env["service.order"].sudo().create(service_vals)
            srv.action_submit_order()

            # ----------------------------------------------------------
            # 3. Create Quotation with correct quantities
            # ----------------------------------------------------------
            order_line_vals = []
            Product = request.env["product.product"].sudo()
            for pid, qty in lines:
                prod = Product.browse(pid)
                order_line_vals.append((0, 0, {
                    "product_id": pid,
                    "name": prod.display_name,
                    "product_uom_qty": qty,
                    "product_uom": prod.uom_id.id,
                    "price_unit": prod.lst_price,
                }))

            quotation_vals = {
                "partner_id": service_vals["customer_id"],
                "origin": srv.name,
                "order_line": order_line_vals,
            }
            quotation = request.env["sale.order"].sudo().create(quotation_vals)
            srv.sale_order_id = quotation.id           # optional link

            # ----------------------------------------------------------
            # 4. Redirect
            # ----------------------------------------------------------
            if not request.env.user._is_public():
                return request.redirect(
                    f"/web#id={quotation.id}&model=sale.order&view_type=form")
            return request.redirect("/station-service-order/thanks")

        # ---------------- Error path ----------------
        except Exception as e:
            products = request.env["product.product"].sudo().search(
                self._get_service_order_domain(post.get("search", "")),
                order="name asc")
            partner = (request.env.user.partner_id
                       if not request.env.user._is_public() else False)
            return request.render(
                "portal_service_order.service_order_template",
                {"products": products, "partner": partner,
                 "error": str(e), "search": post.get("search", "")})

    # ------------------------------------------------------------------
    # GET  /station-service-order/thanks
    # ------------------------------------------------------------------
    @http.route("/station-service-order/thanks",
                type="http", auth="public", website=True)
    def service_order_thanks(self, **kwargs):
        return request.render("portal_service_order.thanks_template")
