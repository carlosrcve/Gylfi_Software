            st.markdown("### 🆕 Generar Nueva Retención de ISLR")

            # --- BLINDAJE LOCAL DE FECHAS Y DB ACTIVA ---
            import calendar
            from datetime import date as d_tipo

            db_segura_islr = db_actual or st.session_state.get("DB_ACTUAL")
            anio_fiscal = int(st.session_state.get("ejercicio_fiscal") or d_tipo.today().year)
            mes_defecto = 10
            ultimo_dia_mes = calendar.monthrange(anio_fiscal, mes_defecto)[1]

            col_fecha1, col_fecha2 = st.columns(2)
            f_xml_desde_n = col_fecha1.date_input(
                "Desde",
                value=d_tipo(anio_fiscal, mes_defecto, 1),
                key="islr_nueva_desde",
            )
            f_xml_hasta_n = col_fecha2.date_input(
                "Hasta",
                value=d_tipo(anio_fiscal, mes_defecto, ultimo_dia_mes),
                key="islr_nueva_hasta",
            )

            # Claves de sesión exclusivas de ISLR para no interferir con IVA
            k_islr_ids = f"islr_facturas_procesadas_ids_{db_segura_islr}"
            k_islr_hist = f"islr_historial_retenciones_sesion_{db_segura_islr}"
            k_islr_df = f"islr_df_retencion_{db_segura_islr}"
            k_islr_prov = f"islr_df_prov_fiscal_{db_segura_islr}"
            k_islr_pdf_listo = f"islr_pdf_listo_{db_segura_islr}"
            k_islr_datos_pdf = f"islr_datos_pdf_{db_segura_islr}"

            if k_islr_ids not in st.session_state:
                st.session_state[k_islr_ids] = []
            if k_islr_hist not in st.session_state:
                st.session_state[k_islr_hist] = []
            if k_islr_pdf_listo not in st.session_state:
                st.session_state[k_islr_pdf_listo] = False
            if k_islr_datos_pdf not in st.session_state:
                st.session_state[k_islr_datos_pdf] = None

            col_c1, col_c2 = st.columns(2)
            with col_c1:
                if st.button("🔍 Consultar Facturas y Proveedores", use_container_width=True, key=f"islr_btn_consultar_{db_segura_islr}"):
                    conn = conectar_db(db_segura_islr)
                    if conn:
                        try:
                            with conn.cursor() as cursor:
                                if db_segura_islr:
                                    cursor.execute(f"USE {db_segura_islr}")

                            st.session_state[k_islr_prov] = ejecutar_consulta(
                                "SELECT rif, razon_social, direccion_fiscal FROM proveedores", conn
                            )

                            query = """
                                SELECT
                                    lc.id AS id,
                                    lc.fecha_operacion AS fecha_operacion,
                                    NULL AS id_sec,
                                    lc.rif AS rif_retenido,
                                    COALESCE(p.razon_social, 'PROVEEDOR NO ENCONTRADO') AS proveedor_nombre,
                                    COALESCE(p.direccion_fiscal, 'DIRECCIÓN NO REGISTRADA') AS proveedor_direccion,
                                    lc.n_factura AS numero_factura,
                                    lc.n_control AS numero_control,
                                    NULL AS codigo_concepto,
                                    lc.base_imponible AS monto_operacion,
                                    0.00 AS porcentaje_retencion, 0.00 AS monto_retenido,
                                    NULL AS periodo_retenido,
                                    0.00 AS sustraendo,
                                    NULL AS n_comprob_islr
                                FROM libro_compras lc
                                LEFT JOIN (
                                    SELECT razon_social, direccion_fiscal,
                                           TRIM(REPLACE(REPLACE(rif, '-', ''), ' ', '')) AS rif_limpio
                                    FROM proveedores
                                ) p ON TRIM(REPLACE(REPLACE(lc.rif, '-', ''), ' ', '')) COLLATE utf8mb4_unicode_ci = p.rif_limpio COLLATE utf8mb4_unicode_ci
                                WHERE (lc.retencion_islr_realizada = 0 OR lc.retencion_islr_realizada IS NULL OR lc.retencion_islr_realizada = FALSE)
                                AND lc.fecha_operacion BETWEEN %s AND %s
                                ORDER BY lc.fecha_operacion ASC
                            """

                            df_temp = ejecutar_consulta(query, conn, params=(f_xml_desde_n, f_xml_hasta_n))

                            if df_temp is not None and not df_temp.empty and st.session_state[k_islr_ids]:
                                df_temp = df_temp[~df_temp["id"].isin(st.session_state[k_islr_ids])]

                            st.session_state[k_islr_df] = df_temp if df_temp is not None else pd.DataFrame()

                            if not st.session_state[k_islr_df].empty:
                                st.success(f"✅ ¡Se encontraron {len(st.session_state[k_islr_df])} facturas en el rango!")
                            else:
                                st.warning("⚠️ No se encontraron registros de facturas en el libro de compras para el rango de fechas seleccionado.")

                        except Exception as e:
                            st.error(f"❌ Error al consultar la base de datos: {e}")
                        finally:
                            conn.close()

            with col_c2:
                if st.button("🔄 Refrescar Directorio Manualmente", use_container_width=True, key=f"islr_btn_refrescar_{db_segura_islr}"):
                    conn = conectar_db(db_segura_islr)
                    if conn:
                        try:
                            st.session_state[k_islr_prov] = ejecutar_consulta(
                                "SELECT rif, razon_social, direccion_fiscal FROM proveedores", conn
                            )
                            st.info("📂 Directorio actualizado manualmente.")
                        finally:
                            conn.close()

            # --- MENSAJE INFORMATIVO DE RETENCIONES REALIZADAS EN LA SESIÓN ---
            if st.session_state[k_islr_hist]:
                st.success("📌 **Facturas inhabilitadas / Retenciones aplicadas en esta sesión:**")
                for item in st.session_state[k_islr_hist]:
                    st.markdown(
                        f"- 📄 **Factura N°:** {item['factura']} | **Proveedor:** {item['proveedor']} | "
                        f"**Comprobante N°:** `{item['comprobante']}` | **Monto Retenido:** Bs. {item['monto']:,.2f}"
                    )
                st.markdown("---")

            # Filtrar el DataFrame en tiempo real por si quedan IDs procesados
            if k_islr_df in st.session_state and not st.session_state[k_islr_df].empty:
                if st.session_state[k_islr_ids]:
                    st.session_state[k_islr_df] = st.session_state[k_islr_df][
                        ~st.session_state[k_islr_df]["id"].isin(st.session_state[k_islr_ids])
                    ]

            if k_islr_df in st.session_state and not st.session_state[k_islr_df].empty:
                columnas_a_mostrar = [
                    "fecha_operacion", "rif_retenido", "proveedor_nombre",
                    "numero_factura", "numero_control", "monto_operacion",
                ]

                df_temp = st.session_state[k_islr_df][columnas_a_mostrar].copy()

                if "monto_operacion" in df_temp.columns:
                    df_temp["monto_operacion"] = pd.to_numeric(df_temp["monto_operacion"], errors="coerce").fillna(0.0)
                    df_temp["monto_operacion"] = df_temp["monto_operacion"].apply(
                        lambda x: f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                    )

                df_styled = df_temp.style.set_properties(
                    subset=["monto_operacion"],
                    **{"text-align": "right"},
                ).set_table_styles([
                    {"selector": "th.col5", "props": [("text-align", "right")]}
                ])

                sel_f = st.dataframe(
                    df_styled,
                    on_select="rerun",
                    selection_mode="single-row",
                    hide_index=True,
                    use_container_width=True,
                    key=f"islr_tabla_facturas_{db_segura_islr}",
                )

                if sel_f.selection.rows:
                    f_data = st.session_state[k_islr_df].iloc[sel_f.selection.rows[0]]

                    with st.form(key=f"form_final_islr_{db_segura_islr}_{f_data['id']}"):
                        st.markdown("#### 🛠️ Datos del Comprobante")
                        c1, c2, c3 = st.columns([3, 4, 5])

                        rif_r = c1.text_input("RIF", value=str(f_data["rif_retenido"]))
                        id_seguro = f_data.get("id") or 0
                        val_sugerido = f_data["fecha_operacion"].strftime("%Y%m") + str(id_seguro).zfill(8)
                        n_comprob_manual = c2.text_input("N° Comprobante (Manual)", value=val_sugerido)

                        valor_razon = str(f_data.get("proveedor_nombre", ""))
                        valor_dir = str(f_data.get("proveedor_direccion", ""))

                        if valor_razon == "PROVEEDOR NO ENCONTRADO":
                            st.warning("⚠️ Proveedor no encontrado en el directorio. Por favor ingrese los datos manualmente:")
                            valor_razon = ""
                            valor_dir = ""

                        if valor_dir in ["DIRECCIÓN NO REGISTRADA", "NONE", ""]:
                            valor_dir = ""

                        razon_r = c3.text_input("Razón Social", value=valor_razon, key=f"islr_razon_{db_segura_islr}_{id_seguro}")

                        if valor_dir.strip() != "":
                            dir_r = st.text_input("Dirección", value=valor_dir, key=f"islr_dir_{db_segura_islr}_{id_seguro}")
                        else:
                            st.warning("⚠️ PROVEEDOR SIN DIRECCIÓN REGISTRADA")
                            dir_r = st.text_input(
                                "Dirección",
                                value="",
                                placeholder="Escriba la dirección fiscal aquí...",
                                key=f"islr_dir_{db_segura_islr}_{id_seguro}",
                            )

                        c7, c8, c9 = st.columns(3)
                        base_r = c7.number_input("Base Imponible", value=float(f_data["monto_operacion"]))
                        porc_r = c8.number_input("% Retención", value=3.0)
                        codigo_r = c9.text_input("Código Concepto", value="001", help="Ingresa el código del SENIAT (ej. 001, 002)")

                        try:
                            porc_actual = float(porc_r) if porc_r is not None else 0.0
                        except ValueError:
                            porc_actual = 0.0

                        if rif_r.upper().startswith(("V", "E")) and porc_actual > 0:
                            val_sust = calcular_sustraendo(porc_actual)
                        else:
                            val_sust = 0.00

                        sust_r = c9.number_input(
                            "Sustraendo",
                            value=float(val_sust),
                            format="%.2f",
                            key=f"islr_sust_{db_segura_islr}_{id_seguro}",
                        )

                        btn_procesar = st.form_submit_button("🚀 Procesar y Guardar")

                        if btn_procesar:
                            m_final = round(float((float(base_r) * (float(porc_r) / 100)) - float(sust_r)), 2)

                            if comprobar_existencia_comprobante(n_comprob_manual):
                                st.error(f"⚠️ El comprobante **{n_comprob_manual}** ya existe.")
                            else:
                                exito, _ = registrar_retencion_islr_db(
                                    int(id_seguro), rif_r, razon_r, dir_r,
                                    str(f_data["numero_factura"]), str(f_data["numero_control"]),
                                    f_data["fecha_operacion"], codigo_r, base_r, porc_r,
                                    sust_r, f_data["fecha_operacion"].strftime("%Y%m"),
                                    m_final, n_comprob_manual,
                                )

                                if exito:
                                    st.session_state[k_islr_ids].append(id_seguro)
                                    st.session_state[k_islr_hist].append({
                                        "factura": str(f_data["numero_factura"]),
                                        "proveedor": razon_r,
                                        "comprobante": n_comprob_manual,
                                        "monto": m_final,
                                    })
                                    st.session_state[k_islr_datos_pdf] = {
                                        "agente": DATOS_EMPRESA,
                                        "sujeto": {"rif": rif_r, "nombre": razon_r, "direccion": dir_r},
                                        "factura": str(f_data["numero_factura"]),
                                        "control": str(f_data["numero_control"]),
                                        "base": base_r,
                                        "porcentaje": porc_r,
                                        "sustraendo": sust_r,
                                        "total_retenido": m_final,
                                        "fecha_emision": f_data["fecha_operacion"].strftime("%d/%m/%Y"),
                                        "fecha_operacion": f_data["fecha_operacion"],
                                        "n_comprobante": n_comprob_manual,
                                    }
                                    st.session_state[k_islr_pdf_listo] = True
                                    st.success(f"✅ Comprobante N° {n_comprob_manual} registrado y factura inhabilitada de la lista.")
                                    st.rerun()

            # Bloque de descarga
            if st.session_state[k_islr_pdf_listo] and st.session_state[k_islr_datos_pdf]:
                st.write("---")
                st.info("💡 El comprobante está listo para descargar.")
                conn_pdf = conectar_db(db_segura_islr)
                pdf_bytes = b""
                if conn_pdf:
                    try:
                        pdf_bytes = generar_comprobante_pdf(st.session_state[k_islr_datos_pdf], conn_pdf)
                    finally:
                        conn_pdf.close()

                st.download_button(
                    label="📥 DESCARGAR COMPROBANTE PDF AHORA",
                    data=pdf_bytes,
                    file_name=f"Retencion_{st.session_state[k_islr_datos_pdf]['n_comprobante']}.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                    key=f"islr_btn_download_final_{db_segura_islr}",
                )

                if st.button("➕ Registrar otra retención", key=f"islr_btn_otra_{db_segura_islr}"):
                    st.session_state[k_islr_pdf_listo] = False
                    st.session_state[k_islr_datos_pdf] = None
                    st.rerun()
