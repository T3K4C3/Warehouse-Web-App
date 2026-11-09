import os
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages


def fix_date(df):
    if "DATE" not in df.columns:
        return df

    if pd.api.types.is_numeric_dtype(df["DATE"]):
        df["DATE"] = pd.to_datetime(df["DATE"], unit="d", origin="1899-12-30")
        df["DATE"] = df["DATE"].dt.strftime("%d-%m-%Y")
        return df

    parsed = pd.to_datetime(df["DATE"], dayfirst=True, errors="coerce")
    if parsed.notna().any():
        df["DATE"] = parsed.dt.strftime("%d-%m-%Y")
        return df

    df["DATE"] = df["DATE"].astype(str)
    parts = df["DATE"].str.split("-", expand=True)
    if parts.shape[1] == 3:
        df["DATE"] = parts[2] + "-" + parts[1] + "-" + parts[0]
    return df


def style_horizontal_axis(ax, values, extra_ratio=0.22):
    max_val = float(np.max(values)) if len(values) > 0 else 0.0
    upper = max(1.0, max_val * (1 + extra_ratio))
    ax.set_xlim(0, upper)


def normalize_excel_input(value, default=""):
    value = value.strip() or default
    root, ext = os.path.splitext(value)
    if value and not ext:
        return f"{value}.xlsx"
    return value


def process_productivity(f_task, f_detail, f_orders, f_asn, f_trans, f_pack, output_dir):
    df_task = pd.read_excel(f_task)
    df_detail = pd.read_excel(f_detail)
    df_orders_raw = pd.read_excel(f_orders)
    df_asn = pd.read_excel(f_asn)
    df_move = pd.read_excel(f_trans)
    df_pack = pd.read_excel(f_pack)

    df_task = df_task.rename(columns={
        "Task Type": "TASKTYPE",
        "Status": "STATUS",
        "To LPN": "ID",
        "Item": "SKU",
        "User": "ADDWHO",
        "Quantity": "QTY",
    })

    df_detail = df_detail[["ORDERKEY", "ID", "CARTONTYPE", "QTY", "SKU", "ADDWHO"]]

    df_orders_raw = df_orders_raw[[
        "ORDERKEY",
        "STORERKEY",
        "C_COMPANY",
        "TOTALQTY",
        "TOTALCUBE",
        "TOTALGROSSWGT",
        "ORDERGROUP",
        "ROUTE",
        "EXT_UDF_STR13",
    ]]

    df_pack = df_pack[["PACKKEY", "PACKDESCR", "PALLET"]].rename(
        columns={"PACKKEY": "SKU", "PACKDESCR": "DESCRIPTION"}
    )

    df_asn = df_asn[["ASN/Receipt", "Item", "Description", "Received Qty", "Date Created", "Created By"]].rename(columns={
        "ASN/Receipt": "ASN",
        "Item": "SKU",
        "Description": "DESCRIPTION",
        "Received Qty": "QTY",
        "Date Created": "DATE CREATE",
        "Created By": "USER",
    })

    df_move = df_move[["Activity", "Date", "Item", "To Location", "From Location", "To LPN", "Quantity", "User"]].rename(columns={
        "Activity": "ACTIVITY",
        "Date": "DATE CREATE",
        "Item": "SKU",
        "To Location": "TOLOCATION",
        "From Location": "FROMLOCATION",
        "To LPN": "LPN",
        "Quantity": "QTY",
        "User": "USER",
    })

    df_pickers = df_task[df_task["TASKTYPE"] == "Dynamic Picks"].copy()
    df_load = df_task[df_task["TASKTYPE"] == "Loading"].copy()
    df_pickers = df_pickers[df_pickers["STATUS"] == "Completed"].copy()
    df_load = df_load[df_load["STATUS"] == "Completed"].copy()

    df_pickers["QTY"] = pd.to_numeric(df_pickers["QTY"], errors="coerce").fillna(0).astype(int)
    df_pickers["Start Time"] = pd.to_datetime(df_pickers["Start Time"], format="%d/%m/%Y, %H:%M", errors="coerce")
    df_pickers["DATE START"] = df_pickers["Start Time"].dt.date
    df_pickers["TIME START"] = df_pickers["Start Time"].dt.time
    df_pickers["End Time"] = pd.to_datetime(df_pickers["End Time"], format="%d/%m/%Y, %H:%M", errors="coerce")
    df_pickers["DATE END"] = df_pickers["End Time"].dt.date
    df_pickers["TIME END"] = df_pickers["End Time"].dt.time
    df_pickers["ID"] = df_pickers["ID"].astype(str)

    df_load["QTY"] = pd.to_numeric(df_load["QTY"], errors="coerce").fillna(0).astype(int)
    df_load["ID"] = df_load["ID"].astype(str)
    df_load["Start Time"] = pd.to_datetime(df_load["Start Time"], format="%d/%m/%Y, %H:%M", errors="coerce")
    df_load["DATE START"] = df_load["Start Time"].dt.date
    df_load["TIME START"] = df_load["Start Time"].dt.time
    df_load["End Time"] = pd.to_datetime(df_load["End Time"], format="%d/%m/%Y, %H:%M", errors="coerce")
    df_load["DATE END"] = df_load["End Time"].dt.date
    df_load["TIME END"] = df_load["End Time"].dt.time

    df_pack["PALLET"] = pd.to_numeric(df_pack["PALLET"], errors="coerce").fillna(0).astype(int)
    df_detail["QTY"] = pd.to_numeric(df_detail["QTY"], errors="coerce").fillna(0).astype(int)
    df_detail["ID"] = df_detail["ID"].astype(str)

    df_orders_raw["TOTALQTY"] = pd.to_numeric(df_orders_raw["TOTALQTY"], errors="coerce").fillna(0).astype(int)
    df_orders_raw["TOTALCUBE"] = pd.to_numeric(df_orders_raw["TOTALCUBE"], errors="coerce").astype(float)
    df_orders_raw["TOTALGROSSWGT"] = pd.to_numeric(df_orders_raw["TOTALGROSSWGT"], errors="coerce").astype(float)

    df_asn["ASN"] = pd.to_numeric(df_asn["ASN"], errors="coerce").fillna(0).astype(int)
    df_asn["QTY"] = pd.to_numeric(df_asn["QTY"], errors="coerce").fillna(0).astype(int)
    df_asn["DATE CREATE"] = pd.to_datetime(df_asn["DATE CREATE"], format="%d/%m/%Y, %H:%M", errors="coerce")
    df_asn["DATE"] = df_asn["DATE CREATE"].dt.date
    df_asn["TIME"] = df_asn["DATE CREATE"].dt.time

    df_move["QTY"] = pd.to_numeric(df_move["QTY"], errors="coerce").fillna(0).astype(int)
    df_move["DATE CREATE"] = pd.to_datetime(df_move["DATE CREATE"], format="%d/%m/%Y, %H:%M", errors="coerce")
    df_move["DATE"] = df_move["DATE CREATE"].dt.date
    df_move["TIME"] = df_move["DATE CREATE"].dt.time
    df_move["LPN"] = df_move["LPN"].astype(str)

    df_detail = df_detail.drop_duplicates(subset=["ID", "SKU"])
    df_shipment_detail = df_detail.merge(df_orders_raw, on="ORDERKEY", how="inner")

    df_shipment = df_pickers.merge(df_shipment_detail, on=["ID", "SKU"], how="inner")
    df_shipment = df_shipment.drop(columns=["Start Time", "End Time", "DATE END", "QTY_y", "ADDWHO_y"])
    df_shipment = df_shipment.rename(columns={"ADDWHO_x": "ADDWHO", "QTY_x": "QTY", "DESCRIPTION_x": "DESCRIPTION"})
    df_shipment = df_shipment.sort_values(by=["ADDWHO", "DATE START", "TIME START"])
    df_shipment["DATETIME START"] = pd.to_datetime(df_shipment["DATE START"].astype(str) + " " + df_shipment["TIME START"].astype(str), errors="coerce")
    df_shipment["DATETIME END"] = pd.to_datetime(df_shipment["DATE START"].astype(str) + " " + df_shipment["TIME END"].astype(str), errors="coerce")
    df_shipment["USER_PREV_END"] = df_shipment.groupby(["ADDWHO", "DATE START"])["DATETIME END"].shift(1)
    df_shipment["USER_GAP"] = ((df_shipment["DATETIME START"] - df_shipment["USER_PREV_END"]).dt.total_seconds() / 60).fillna(0).clip(lower=0)

    gap_threshold = 20
    df_shipment = df_shipment.sort_values(by=["ORDERKEY", "DATETIME END"])
    df_shipment["PREV_END_TIME"] = df_shipment.groupby("ORDERKEY")["DATETIME END"].shift(1)
    df_shipment["TIME_SINCE_PREV"] = ((df_shipment["DATETIME START"] - df_shipment["PREV_END_TIME"]).dt.total_seconds() / 60).fillna(0).clip(lower=0)
    df_shipment["BLOCK"] = (df_shipment["TIME_SINCE_PREV"] > gap_threshold).astype(int)
    df_shipment["BLOCK"] = df_shipment.groupby("ORDERKEY")["BLOCK"].cumsum()
    df_shipment = df_shipment.sort_values(by=["ORDERKEY", "DATE START", "DATETIME START"])
    df_shipment["ORDER_PREV_END"] = df_shipment.groupby(["ORDERKEY", "DATE START"])["DATETIME END"].shift(1)
    df_shipment["ORDER_GAP"] = ((df_shipment["DATETIME START"] - df_shipment["ORDER_PREV_END"]).dt.total_seconds() / 60).fillna(0).clip(lower=0)
    df_shipment = df_shipment.rename(columns={"USER_GAP": "GAP"})
    df_shipment = df_shipment.drop(columns=["PREV_END_TIME", "TIME_SINCE_PREV"], errors="ignore")

    df_orders_final = df_shipment.groupby(["ADDWHO", "ORDERKEY", "BLOCK"]).agg(
        DATE_START=("DATE START", "min"),
        TIME_START=("TIME START", "min"),
        TIME_END=("TIME END", "max"),
        QTY=("QTY", "sum"),
        USER=("ADDWHO", "first"),
        ID=("ID", "first"),
        SKU=("SKU", "first"),
        TOTALQTY=("TOTALQTY", "first"),
        ORDERGROUP=("ORDERGROUP", "first"),
        SHIP_TO=("C_COMPANY", "first"),
        CARTONTYPE=("CARTONTYPE", "first"),
        OWNER=("STORERKEY", "first"),
    ).reset_index()

    df_orders_final["DURATION ORDER MIN"] = (
        pd.to_datetime(df_orders_final["TIME_END"].astype(str), format="%H:%M:%S", errors="coerce")
        - pd.to_datetime(df_orders_final["TIME_START"].astype(str), format="%H:%M:%S", errors="coerce")
    ).dt.total_seconds() / 60

    df_orders_final = df_orders_final.sort_values(["USER", "DATE_START", "TIME_START"])
    df_orders_final["PREVIOUS_ORDER_END"] = df_orders_final.groupby(["USER", "DATE_START"])["TIME_END"].shift(1)
    df_orders_final["ORDER GAP MIN"] = (
        pd.to_datetime(df_orders_final["DATE_START"].astype(str) + " " + df_orders_final["TIME_START"].astype(str), errors="coerce")
        - pd.to_datetime(df_orders_final["DATE_START"].astype(str) + " " + df_orders_final["PREVIOUS_ORDER_END"].astype(str), errors="coerce")
    ).dt.total_seconds() / 60
    df_orders_final["ORDER GAP MIN"] = df_orders_final["ORDER GAP MIN"].fillna(0).clip(lower=0)
    df_orders_final["ORDER GAP"] = pd.to_timedelta(df_orders_final["ORDER GAP MIN"], unit="m").astype(str).str[-8:]
    df_orders_final = df_orders_final.sort_values(["ORDERKEY", "BLOCK", "TIME_START"])
    df_orders_final["CUM_PICK"] = df_orders_final.groupby("ORDERKEY")["QTY"].cumsum()
    df_orders_final["REMAINQTY"] = df_orders_final["TOTALQTY"] - df_orders_final["CUM_PICK"]
    df_orders_final["DURATION ORDER"] = pd.to_timedelta(df_orders_final["DURATION ORDER MIN"], unit="m").astype(str).str[-8:]

    df_load = df_load.drop_duplicates(subset="ID")
    df_shipment_load = df_load.merge(df_shipment_detail, on="ID", how="left")
    df_shipment_load = df_shipment_load.drop_duplicates(subset="ID")
    df_shipment_load = df_shipment_load[["ADDWHO_x", "ID", "ORDERKEY", "DATE START", "TIME START", "TIME END", "ROUTE", "TOTALGROSSWGT", "TOTALCUBE", "EXT_UDF_STR13"]]
    df_shipment_load = df_shipment_load.rename(columns={"ADDWHO_x": "USER", "EXT_UDF_STR13": "SHIP", "ROUTE": "LOAD"})
    df_shipment_load = df_shipment_load.sort_values(by=["USER", "DATE START", "TIME START"])

    df_load_user = df_shipment_load.groupby(["USER", "DATE START", "LOAD"]).agg(
        TOTALDROPID=("ID", "nunique"),
        TOTALORDERS=("ORDERKEY", "nunique"),
        DATE=("DATE START", "first"),
        TIME_START=("TIME START", "min"),
        TIME_END=("TIME END", "max"),
        ROUTE=("SHIP", "first"),
    ).reset_index()
    df_load_user["DURATION MIN"] = (
        pd.to_datetime(df_load_user["TIME_END"].astype(str), format="%H:%M:%S", errors="coerce")
        - pd.to_datetime(df_load_user["TIME_START"].astype(str), format="%H:%M:%S", errors="coerce")
    ).dt.total_seconds() / 60
    df_load_user["DURATION"] = pd.to_timedelta(df_load_user["DURATION MIN"], unit="m").astype(str).str[-8:]

    df_shipment_load = df_shipment_load.drop_duplicates(subset="ORDERKEY")
    df_cubic_load = df_shipment_load.groupby(["LOAD"]).agg(TOTALWGT=("TOTALGROSSWGT", "sum"), TOTALCUBE=("TOTALCUBE", "sum"))
    df_load_final = df_load_user.merge(df_cubic_load, on="LOAD", how="left")
    df_load_final["TOTALWGT"] = df_load_final["TOTALWGT"].round(2)
    df_load_final["TOTALCUBE"] = df_load_final["TOTALCUBE"].round(2)

    df_asn = df_asn[df_asn["QTY"] != 0]
    df_asn_qty = df_asn.groupby(["ASN", "SKU", "USER", "DATE"])["QTY"].sum().reset_index(name="QTYSKU")
    df_detail_asn = df_asn_qty.merge(df_pack, on="SKU", how="left").sort_values(["DATE", "USER"])
    df_detail_asn["TOTALPALLET"] = (df_detail_asn["QTYSKU"] / df_detail_asn["PALLET"]).astype(float).round(2)
    df_asn_total = df_detail_asn.groupby("ASN")["TOTALPALLET"].sum().round(2)

    receipt_gap_threshold = 30
    df_asn_events = df_asn[["ASN", "USER", "DATE", "TIME", "QTY"]].copy()
    df_asn_events["DATETIME"] = pd.to_datetime(
        df_asn_events["DATE"].astype(str) + " " + df_asn_events["TIME"].astype(str),
        errors="coerce",
    )
    df_asn_events = df_asn_events.sort_values(["ASN", "USER", "DATE", "DATETIME"])
    df_asn_events["PREV_DATETIME"] = df_asn_events.groupby(["ASN", "USER", "DATE"])["DATETIME"].shift(1)
    df_asn_events["RECEIPT_GAP_MIN"] = ((df_asn_events["DATETIME"] - df_asn_events["PREV_DATETIME"]).dt.total_seconds() / 60).fillna(0).clip(lower=0)
    df_asn_events["BLOCK"] = (df_asn_events["RECEIPT_GAP_MIN"] > receipt_gap_threshold).astype(int)
    df_asn_events["BLOCK"] = df_asn_events.groupby(["ASN", "USER", "DATE"])["BLOCK"].cumsum()

    df_user_asn = df_asn_events.groupby(["ASN", "DATE", "USER", "BLOCK"]).agg(
        TOTALQTY=("QTY", "sum"),
        TIME_START=("TIME", "min"),
        TIME_END=("TIME", "max"),
    ).reset_index()

    df_move_times = df_move.groupby(["USER", "DATE"]).agg(MOVE_START=("TIME", "min"), MOVE_END=("TIME", "max")).reset_index()
    df_user_asn = df_user_asn.merge(df_move_times, on=["USER", "DATE"], how="left")

    start_dt = pd.to_datetime(df_user_asn["TIME_START"].astype(str), format="%H:%M:%S", errors="coerce")
    end_dt = pd.to_datetime(df_user_asn["TIME_END"].astype(str), format="%H:%M:%S", errors="coerce")
    df_user_asn["DURATION RECEIPT MIN"] = (end_dt - start_dt).dt.total_seconds() / 60
    missing_time_mask = start_dt.isna() | end_dt.isna()
    df_user_asn.loc[missing_time_mask, "DURATION RECEIPT MIN"] = (
        pd.to_datetime(df_user_asn.loc[missing_time_mask, "MOVE_END"].astype(str), format="%H:%M:%S", errors="coerce")
        - pd.to_datetime(df_user_asn.loc[missing_time_mask, "MOVE_START"].astype(str), format="%H:%M:%S", errors="coerce")
    ).dt.total_seconds() / 60
    df_user_asn["DURATION RECEIPT MIN"] = df_user_asn["DURATION RECEIPT MIN"].fillna(0).clip(lower=0)
    df_user_asn["DURATION"] = pd.to_timedelta(df_user_asn["DURATION RECEIPT MIN"], unit="m").astype(str).str[-8:]

    df_user_asn_day = df_user_asn.merge(df_asn_total, on="ASN", how="left").sort_values(["DATE", "USER", "ASN", "BLOCK"])
    df_user_asn_day = df_user_asn_day.rename(columns={
        "TOTALQTY": "RECEIVED QTY",
        "TOTALPALLET": "PALLET QTY",
        "TIME_START": "START RECEIPT",
        "TIME_END": "END RECEIPT",
        "DURATION": "DURATION RECEIPT",
    })
    df_detail_asn = df_detail_asn.rename(columns={"QTYSKU": "RECEIVED QTY", "TOTALPALLET": "PALLET QTY"})

    exclude_loc = ["PICKTO", "INTRANSIT", "STAGE", "LOST", "CONSUMO_INTERNO", "DAMAGE", "RETURN"]
    df_move = df_move[df_move["ACTIVITY"] == "Move"]
    df_move = df_move[~df_move["TOLOCATION"].isin(exclude_loc)]
    df_move = df_move.drop_duplicates(subset="LPN")

    df_move["TOLEVEL"] = pd.to_numeric(
        df_move["TOLOCATION"].astype(str).str[6:8],
        errors="coerce",
    )
    df_move = df_move.dropna(subset=["TOLEVEL"]).copy()
    df_move["TOLEVEL"] = df_move["TOLEVEL"].astype(int)
    df_move["TYPE"] = df_move["TOLEVEL"].apply(lambda x: "REPLENISHMENT" if x < 9 else "PUTAWAY")
    df_move_user = df_move.groupby(["DATE", "USER", "TYPE"]).size().reset_index(name="QTY MOVES")
    df_move_user["ESTIMATED MIN"] = df_move_user["QTY MOVES"] * 3

    df_putaway_time = (
        df_move_user[df_move_user["TYPE"] == "PUTAWAY"]
        .groupby(["USER", "DATE"])["ESTIMATED MIN"]
        .sum()
        .reset_index(name="PUTAWAY MIN")
    )
    df_replen_time = (
        df_move_user[df_move_user["TYPE"] == "REPLENISHMENT"]
        .groupby(["USER", "DATE"])["ESTIMATED MIN"]
        .sum()
        .reset_index(name="REPLENISHMENT MIN")
    )

    df_task_time = pd.read_excel(f_task)
    df_task_time["Start Time"] = pd.to_datetime(df_task_time["Start Time"], format="%d/%m/%Y, %H:%M", errors="coerce")
    df_task_time["DATE START"] = df_task_time["Start Time"].dt.date
    df_task_time["TIME START"] = df_task_time["Start Time"].dt.time
    df_task_time["End Time"] = pd.to_datetime(df_task_time["End Time"], format="%d/%m/%Y, %H:%M", errors="coerce")
    df_task_time["DATE END"] = df_task_time["End Time"].dt.date
    df_task_time["TIME END"] = df_task_time["End Time"].dt.time
    df_task_time = df_task_time.rename(columns={"User": "USER", "DATE START": "DATE"})
    df_task_time = df_task_time.loc[:, ~df_task_time.columns.duplicated()]

    df_move_with_times = df_move[["USER", "DATE", "TIME"]].copy().rename(columns={"TIME": "MOVE_TIME"})
    df_move_shift_times = df_move_with_times.groupby(["USER", "DATE"]).agg(
        MOVE_TIME_START=("MOVE_TIME", "min"),
        MOVE_TIME_END=("MOVE_TIME", "max"),
    ).reset_index()

    df_task_shift_times = df_task_time.groupby(["USER", "DATE"]).agg(
        TASK_START=("TIME START", "min"),
        TASK_END=("TIME END", "max"),
    ).reset_index()

    df_time_work_improved = df_task_shift_times.merge(
        df_move_shift_times,
        on=["USER", "DATE"],
        how="outer",
    )
    task_start_td = pd.to_timedelta(df_time_work_improved["TASK_START"].astype(str), errors="coerce")
    move_start_td = pd.to_timedelta(df_time_work_improved["MOVE_TIME_START"].astype(str), errors="coerce")
    task_end_td = pd.to_timedelta(df_time_work_improved["TASK_END"].astype(str), errors="coerce")
    move_end_td = pd.to_timedelta(df_time_work_improved["MOVE_TIME_END"].astype(str), errors="coerce")
    df_time_work_improved["START_TOTAL"] = pd.concat([task_start_td, move_start_td], axis=1).min(axis=1)
    df_time_work_improved["END_TOTAL"] = pd.concat([task_end_td, move_end_td], axis=1).max(axis=1)
    df_time_work_improved["WORK MIN"] = (df_time_work_improved["END_TOTAL"] - df_time_work_improved["START_TOTAL"]).dt.total_seconds() / 60
    df_time_work_improved["WORK MIN"] = df_time_work_improved["WORK MIN"].fillna(0).clip(lower=0)

    def _format_td(series):
        out = series.astype(str).str[-8:]
        return out.where(out != "NaT", "00:00:00")

    df_time_work_improved["START SHIFT"] = _format_td(df_time_work_improved["START_TOTAL"])
    df_time_work_improved["END SHIFT"] = _format_td(df_time_work_improved["END_TOTAL"])
    df_time_work_improved["TOTAL SHIFT"] = pd.to_timedelta(df_time_work_improved["WORK MIN"], unit="m").astype(str).str[-8:]
    df_time_work = df_time_work_improved.rename(columns={"DATE": "DATE_WORK"})
    df_time_work = df_time_work[["USER", "DATE_WORK", "START SHIFT", "END SHIFT", "TOTAL SHIFT", "WORK MIN"]]

    df_pick_time = df_orders_final.groupby(["USER", "DATE_START"]).agg(
        PICK_MIN=("DURATION ORDER MIN", "sum"),
        GAP_MIN=("ORDER GAP MIN", "sum"),
    ).reset_index().rename(columns={"DATE_START": "DATE", "PICK_MIN": "PICK MIN", "GAP_MIN": "GAP MIN"})
    df_receipt_time = df_user_asn.groupby(["USER", "DATE"])["DURATION RECEIPT MIN"].sum().reset_index(name="RECEIPT MIN")
    df_load_time = df_load_user.groupby(["USER", "DATE"])["DURATION MIN"].sum().reset_index(name="LOAD MIN")
    df_move_time = df_putaway_time.merge(df_replen_time, on=["USER", "DATE"], how="outer")
    df_move_time = df_move_time.fillna(0)
    df_time_work_merge = df_time_work.rename(columns={"DATE_WORK": "DATE"})

    df_user_work = (
        df_pick_time
        .merge(df_receipt_time, on=["USER", "DATE"], how="outer")
        .merge(df_load_time, on=["USER", "DATE"], how="outer")
        .merge(df_move_time, on=["USER", "DATE"], how="outer")
        .merge(df_time_work_merge, on=["USER", "DATE"], how="outer")
    )

    for col in ["PICK MIN", "GAP MIN", "RECEIPT MIN", "LOAD MIN", "MOVE MIN", "WORK MIN"]:
        if col in df_user_work.columns:
            df_user_work[col] = pd.to_numeric(df_user_work[col], errors="coerce").fillna(0)

    for col in ["START SHIFT", "END SHIFT", "TOTAL SHIFT"]:
        if col in df_user_work.columns:
            df_user_work[col] = df_user_work[col].fillna("00:00:00")

    df_user_work["PICK TIME"] = pd.to_timedelta(df_user_work["PICK MIN"], unit="m").astype(str).str[-8:]
    df_user_work["RECEIPT TIME"] = pd.to_timedelta(df_user_work["RECEIPT MIN"], unit="m").astype(str).str[-8:]
    df_user_work["LOAD TIME"] = pd.to_timedelta(df_user_work["LOAD MIN"], unit="m").astype(str).str[-8:]
    df_user_work["MOVE MIN"] = df_user_work["PUTAWAY MIN"] + df_user_work["REPLENISHMENT MIN"]
    df_user_work["MOVE TIME"] = pd.to_timedelta(df_user_work["MOVE MIN"], unit="m").astype(str).str[-8:]
    df_user_work["TOTAL WORK MIN"] = (
        df_user_work["PICK MIN"]
        + df_user_work["RECEIPT MIN"]
        + df_user_work["LOAD MIN"]
        + df_user_work["PUTAWAY MIN"]
    )
    df_user_work["WORK TIME"] = pd.to_timedelta(df_user_work["TOTAL WORK MIN"], unit="m").astype(str).str[-8:]
    total_shift_td = pd.to_timedelta(df_user_work["TOTAL SHIFT"], errors="coerce")
    work_time_td = pd.to_timedelta(df_user_work["WORK TIME"], errors="coerce")
    df_user_work["DEAD TIME"] = total_shift_td - work_time_td
    df_user_work["DEAD TIME MIN"] = df_user_work["DEAD TIME"].dt.total_seconds() / 60
    break_launch = 30
    df_user_work["DEAD TIME MIN"] = (df_user_work["DEAD TIME MIN"] - break_launch).clip(lower=0)
    df_user_work["DEAD TIME"] = pd.to_timedelta(df_user_work["DEAD TIME MIN"], unit="m").astype(str).str[-8:]
    df_user_work = df_user_work[df_user_work["TOTAL WORK MIN"] > 0]
    df_user_work = df_user_work.drop_duplicates(subset=["USER", "DATE"])
    df_user_work = df_user_work.sort_values(["USER", "DATE"])

    df_user_day = df_orders_final.groupby(["USER", "DATE_START"])["QTY"].sum().reset_index(name="TOTAL QTY")
    orders_qty_df = df_orders_final.groupby(["USER", "DATE_START"])["ORDERKEY"].nunique().reset_index(name="ORDERS QTY")
    mean_gap_df = df_orders_final.groupby(["USER", "DATE_START"])["ORDER GAP MIN"].mean().round(1).reset_index(name="MEAN GAP")
    median_gap_df = df_orders_final.groupby(["USER", "DATE_START"])["ORDER GAP MIN"].median().reset_index(name="MEDIAN GAP")
    df_user_day = df_user_day.merge(orders_qty_df, on=["USER", "DATE_START"], how="left").merge(mean_gap_df, on=["USER", "DATE_START"], how="left").merge(median_gap_df, on=["USER", "DATE_START"], how="left")
    df_user_day = df_user_day.rename(columns={"DATE_START": "DATE"})

    df_shipment = df_shipment.merge(df_pack, on="SKU", how="inner").fillna({"DESCRIPTION": "Not Found"})
    df_shipment = df_shipment.rename(columns={
        "ADDWHO": "USER",
        "DATE START": "DATE",
        "STORERKEY": "OWNER",
        "C_COMPANY": "SHIPT TO",
    })
    df_shipment = df_shipment[[
        "USER",
        "DATE",
        "TIME START",
        "TIME END",
        "OWNER",
        "SHIPT TO",
        "ORDERKEY",
        "QTY",
        "ID",
        "SKU",
        "DESCRIPTION",
        "CARTONTYPE",
    ]]

    df_orders_final = df_orders_final.rename(columns={
        "SHIP_TO": "SHIP TO",
        "DATE_START": "DATE",
        "TOTALQTY": "EXPECTED QTY",
        "TIME_START": "START ORDER",
        "TIME_END": "END ORDER",
        "QTY": "PICK QTY",
        "REMAINQTY": "REMAIN QTY",
        "ORDERGROUP": "ORDER GROUP",
    })
    
    df_orders_final = df_orders_final[[
        "ORDERKEY",
        "USER",
        "DATE",
        "START ORDER",
        "END ORDER",
        "DURATION ORDER",
        "ORDER GAP",
        "EXPECTED QTY",
        "PICK QTY",
        "REMAIN QTY",
        "ORDER GROUP",
        "OWNER",
        "SHIP TO",
    ]]

    df_owner_group_day = df_orders_final.groupby(["USER", "DATE", "OWNER", "ORDER GROUP"]).agg(
    QTY=("PICK QTY", "sum"),
    DURATION_MIN=("DURATION ORDER MIN", "sum")
    ).reset_index()

    df_owner_group_day["QTY"] = df_owner_group_day["QTY"].clip(lower=0)
    df_owner_group_day["DURATION_MIN"] = df_owner_group_day["DURATION_MIN"].clip(lower=0)
    df_owner_group_day["DURATION ORDERS"] = pd.to_timedelta(df_owner_group_day["DURATION_MIN"], unit="m").astype(str).str[-8:]
    df_owner_group_day["QTY/H"] = (
        df_owner_group_day["QTY"] / (df_owner_group_day["DURATION_MIN"] / 60)
    ).replace([np.inf, -np.inf], 0).fillna(0).round(2)

    df_owner_group_day = df_owner_group_day.drop(df_owner_group_day[df_owner_group_day["QTY/H"] == 0].index)
    df_owner_group_day["STATUS"] = np.where(df_owner_group_day["QTY/H"] > 1000, "REVIEW", "OK")

    df_owner_total = df_owner_group_day.groupby(["DATE", "OWNER", "ORDER GROUP"]).agg(
        QTY=("QTY", "sum"),
        DURATION_MIN=("DURATION_MIN", "mean")
    ).reset_index()
    df_owner_total["DURATION_MIN"] = df_owner_total["DURATION_MIN"].clip(lower=0).round(1)
    df_owner_total["DURATION ORDERS"] = pd.to_timedelta(df_owner_total["DURATION_MIN"], unit="m").astype(str).str[-8:]

    df_owner_group_day = df_owner_group_day.drop(columns=["DURATION_MIN"])
    df_owner_total = df_owner_total.drop(columns=["DURATION_MIN"])

    df_load_user = df_load_user[[
        "USER",
        "DATE",
        "LOAD",
        "TIME_START",
        "TIME_END",
        "DURATION",
        "TOTALDROPID",
        "TOTALORDERS",
        "ROUTE",
    ]].rename(columns={
        "TIME_START": "START LOAD",
        "TIME_END": "END LOAD",
        "DURATION": "DURATION LOAD",
        "TOTALDROPID": "TOTAL DROP ID",
        "TOTALORDERS": "TOTAL ORDERS",
        "ROUTE": "ROUTE",
    })

    df_user_asn_day = df_user_asn_day[[
        "ASN",
        "USER",
        "DATE",
        "START RECEIPT",
        "END RECEIPT",
        "DURATION RECEIPT",
        "RECEIVED QTY",
        "PALLET QTY",
    ]]

    df_move_user = df_move_user[["DATE", "USER", "TYPE", "QTY MOVES"]]
    df_user_work = df_user_work[[
        "USER",
        "DATE",
        "START SHIFT",
        "END SHIFT",
        "TOTAL SHIFT",
        "PICK TIME",
        "RECEIPT TIME",
        "LOAD TIME",
        "MOVE TIME",
        "DEAD TIME",
        "WORK TIME",
    ]]

    for df in [df_shipment, df_orders_final, df_user_day, df_detail_asn, df_user_asn_day, df_move_user, df_load_user, df_user_work, df_owner_group_day, df_owner_day]:
        fix_date(df)

    report_dates = pd.DatetimeIndex([])
    for frame in [df_shipment, df_user_day, df_move_user, df_user_asn_day, df_load_user]:
        if "DATE" in frame.columns:
            parsed_dates = pd.to_datetime(frame["DATE"], dayfirst=True, errors="coerce").dropna()
            if not parsed_dates.empty:
                report_dates = report_dates.union(pd.DatetimeIndex(parsed_dates.dt.normalize().unique()))

    report_dates = report_dates.sort_values()
    days = [dt.strftime("%d-%m-%Y") for dt in report_dates]
    if not days:
        raise ValueError("No valid report dates were generated from the input files.")

    df_ordergroup_cases = (
        df_orders_final.pivot_table(
            index="USER",
            columns="ORDER GROUP",
            values="PICK QTY",
            aggfunc="sum",
            fill_value=0,
        )
        .sort_index()
    )
    df_ordergroup_cases["TOTAL CASES"] = df_ordergroup_cases.sum(axis=1)
    df_ordergroup_cases = df_ordergroup_cases.reset_index()

    df_ordergroup_day = (
        df_orders_final.pivot_table(
            index="DATE",
            columns="ORDER GROUP",
            values="PICK QTY",
            aggfunc="sum",
            fill_value=0,
        )
        .sort_index()
    )
    df_ordergroup_day["TOTAL CASES"] = df_ordergroup_day.sum(axis=1)
    df_ordergroup_day = df_ordergroup_day.reset_index()


    output_path = os.path.join(output_dir, f"PRODUCTIVITY_REPORT_{days[0]}_TO_{days[-1]}.xlsx")
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df_shipment.to_excel(writer, sheet_name="Picking Analysis", index=False)
        df_orders_final.to_excel(writer, sheet_name="Order Analysis", index=False)
        df_ordergroup_cases.to_excel(writer, sheet_name="Order Group Analysis", index=False, startrow=1)
        df_user_day.to_excel(writer, sheet_name="User Summary", index=False)
        df_detail_asn.to_excel(writer, sheet_name="ASN Analysis", index=False)
        df_user_asn_day.to_excel(writer, sheet_name="Receipt Summary", index=False)
        df_load_user.to_excel(writer, sheet_name="Load Analysis", index=False)
        df_move_user.to_excel(writer, sheet_name="Moves User", index=False)
        df_user_work.to_excel(writer, sheet_name="Work Summary", index=False)
        df_owner_group_day.to_excel(writer, sheet_name="QTY/H Owner and Order Group", index=False)
        df_owner_total.to_excel(writer, sheet_name="Owner/Order Group", index=False)
        
        wb = writer.book
        for sheet in ["Order Analysis", "Receipt Summary", "Load Analysis", "Work Summary", "Order Group Analysis"]:
            if sheet in wb.sheetnames:
                wb[sheet].sheet_properties.tabColor = "00B050"

    df_shipment["HOUR"] = pd.to_datetime(df_shipment["TIME START"].astype(str), format="%H:%M:%S").dt.hour
    pdf_path = os.path.join(output_dir, f"PRODUCTIVITY_REPORT_{days[0]}_TO_{days[-1]}.pdf")

    df_ordergroup_matrix = (
        df_orders_final.groupby(["USER", "ORDER GROUP"])["PICK QTY"]
        .sum()
        .reset_index()
        .pivot_table(index="USER", columns="ORDER GROUP", values="PICK QTY", aggfunc="sum", fill_value=0)
    )
    df_ordergroup_dist = (
        df_ordergroup_matrix
        .div(df_ordergroup_matrix.sum(axis=1).replace(0, np.nan), axis=0)
        .fillna(0)
        .mul(100)
        .round(1)
    )

    with PdfPages(pdf_path) as pdf:
        for dia in days:
            df_day_user = df_user_day[df_user_day["DATE"] == dia].copy()
            df_day_ship = df_shipment[df_shipment["DATE"] == dia].copy()
            df_day_moves = df_move_user[df_move_user["DATE"] == dia].copy()

            total_cases = df_day_ship["QTY"].sum()
            total_orders = df_day_ship["ORDERKEY"].nunique()
            df_day_owner = df_owner_group_day[df_owner_group_day["DATE"] == dia]
            avg_qty_h = df_day_owner["QTY/H"].mean() if not df_day_owner.empty else 0
            
            cases_hour = df_day_ship.groupby("HOUR")["QTY"].sum().sort_index()
            peak_hour = cases_hour.idxmax() if not cases_hour.empty else "-"
            peak_value = cases_hour.max() if not cases_hour.empty else 0

            fig, axes = plt.subplots(2, 2, figsize=(19, 14), dpi=150)
            header_height = 0.18
            fig.subplots_adjust(top=1 - header_height - 0.02)
            header = fig.add_axes([0, 1 - header_height, 1, header_height], zorder=-1)
            header.set_axis_off()
            header.text(0.5, 0.70, f"PRODUCTIVITY REPORT - {dia}", ha="center", va="center", fontsize=18, fontweight="bold")
            kpi_text = f"TOTAL CASES: {total_cases:,.0f}  |  TOTAL ORDERS: {total_orders:,.0f}  |  AVG QTY/H: {avg_qty_h:,.1f}  |  PEAK HOUR: {peak_hour}:00 ({peak_value:,.0f} cases)"
            header.text(0.5, 0.4, kpi_text, ha="center", va="center", fontsize=13, fontweight="bold")

            ax1, ax2, ax3, ax4 = axes[0, 0], axes[0, 1], axes[1, 0], axes[1, 1]
            for ax in [ax1, ax2, ax3, ax4]:
                ax.grid(False)

            user_cases = df_day_user.groupby("USER")["TOTAL QTY"].sum().sort_values(ascending=True)
            if not user_cases.empty:
                best_day_picker_qty = user_cases.idxmax()
                labels = [u.split(".")[0] for u in user_cases.index]
                colors_c = ["mediumseagreen" if u == best_day_picker_qty else "mediumseagreen" for u in user_cases.index]
                bars = ax1.barh(labels, user_cases.values, color=colors_c, height=0.72)
                style_horizontal_axis(ax1, user_cases.values)
                ax1.bar_label(bars, labels=[f"{v:,.0f}" for v in user_cases.values], padding=6, fontsize=9, fontweight="bold")
            else:
                ax1.text(0.5, 0.6, "NO CASES DATA", ha="center", va="center", fontsize=12)
            ax1.set_title("CASES USER", fontweight="bold")

            user_orders = df_day_user.groupby("USER")["ORDERS QTY"].sum().sort_values(ascending=True)
            if not user_orders.empty:
                best_day_picker_orders = user_orders.idxmax()
                labels = [u.split(".")[0] for u in user_orders.index]
                colors_o = ["lightseagreen" if u == best_day_picker_orders else "lightseagreen" for u in user_orders.index]
                bars = ax2.barh(labels, user_orders.values, color=colors_o, height=0.72)
                style_horizontal_axis(ax2, user_orders.values)
                ax2.bar_label(bars, labels=[f"{v:,.0f}" for v in user_orders.values], padding=6, fontsize=9, fontweight="bold")
            else:
                ax2.text(0.5, 0.6, "NO ORDERS DATA", ha="center", va="center", fontsize=12)
            ax2.set_title("ORDERS USER", fontweight="bold")

            if not cases_hour.empty:
                ax3.plot(cases_hour.index, cases_hour.values, linewidth=4.0, color="teal")
            else:
                ax3.text(0.5, 0.6, "NO CASES BY HOUR", ha="center", va="center", fontsize=12)
            ax3.set_title("CASES HOUR", fontweight="bold")
            ax3.set_xticks(cases_hour.index)

            df_day_group = (
                df_orders_final[df_orders_final["DATE"] == dia]
                .groupby(["USER", "ORDER GROUP"])["PICK QTY"]
                .sum()
                .reset_index()
            )
            if not df_day_group.empty:
                pivot_group_day = df_day_group.pivot_table(
                    index="USER",
                    columns="ORDER GROUP",
                    values="PICK QTY",
                    aggfunc="sum",
                    fill_value=0,
                )
                pivot_group_day = (
                    pivot_group_day
                    .div(pivot_group_day.sum(axis=1).replace(0, np.nan), axis=0)
                    .fillna(0)
                    .mul(100)
                )
                user_labels = [x.split(".")[0] for x in pivot_group_day.index]
                y = np.arange(len(user_labels))
                left = np.zeros(len(user_labels))
                palette = plt.cm.tab20(np.linspace(0, 1, max(1, len(pivot_group_day.columns))))
                for order_group, color in zip(pivot_group_day.columns, palette):
                    values = pivot_group_day[order_group].values
                    ax4.barh(y, values, left=left, label=str(order_group), color=color)
                    labels_pct = [f"{v:.1f}%" if v >= 5 else "" for v in values]
                    ax4.bar_label(
                        ax4.containers[-1],
                        labels=labels_pct,
                        label_type="center",
                        fontsize=7,
                        color="white",
                        fontweight="bold",
                    )
                    left = left + values
                ax4.set_yticks(y)
                ax4.set_yticklabels(user_labels, fontsize=8)
                ax4.set_xlim(0, 100)
                ax4.set_title("ORDER GROUP DISTRIBUTION", fontweight="bold")
                ax4.legend(title="ORDER GROUP", fontsize=7, ncol=2)
            else:
                ax4.text(0.5, 0.6, "NO ORDER GROUP DATA", ha="center", va="center", fontsize=12)
                ax4.set_axis_off()

            pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)

        total_cases_global = df_shipment["QTY"].sum()
        total_orders_global = df_orders_final["ORDERKEY"].nunique()
        total_moves_global = df_move_user["QTY MOVES"].sum() if not df_move_user.empty else 0
        cases_hour_global = df_shipment.groupby("HOUR")["QTY"].sum().sort_index()
        peak_hour_global = cases_hour_global.idxmax() if not cases_hour_global.empty else "-"
        peak_value_global = cases_hour_global.max() if not cases_hour_global.empty else 0

        best_picker_qty_name = None
        best_picker_orders_name = None
        if not df_user_day.empty:
            best_picker_qty_name = df_user_day.groupby("USER")["TOTAL QTY"].sum().idxmax()
            best_picker_orders_name = df_user_day.groupby("USER")["ORDERS QTY"].sum().idxmax()

        fig, axes = plt.subplots(2, 2, figsize=(19, 14), dpi=150)
        fig.subplots_adjust(top=0.80)
        header = fig.add_axes([0, 0.82, 1, 0.15], zorder=-1)
        header.set_axis_off()
        header.text(0.5, 0.70, "SUMMARY PRODUCTIVITY REPORT", ha="center", va="center", fontsize=18, fontweight="bold")
        range_text = f"{days[0]} to {days[-1]}" if len(days) > 0 else "Range: N/A"
        header.text(0.5, 0.55, range_text, ha="center", va="center", fontsize=14)
        kpi_text = f"TOTAL CASES: {total_cases_global:,.0f}  |  TOTAL ORDERS: {total_orders_global:,.0f}  |  TOTAL MOVES: {total_moves_global:,.0f}  |  PEAK HOUR: {peak_hour_global}:00 ({peak_value_global:,.0f} cases)"
        header.text(0.5, 0.35, kpi_text, ha="center", va="center", fontsize=13, fontweight="bold")

        ax1, ax2, ax3, ax4 = axes.flatten()
        for ax in [ax1, ax2, ax3, ax4]:
            ax.grid(False)

        user_cases_global = df_user_day.groupby("USER")["TOTAL QTY"].sum().sort_values(ascending=True)
        if not user_cases_global.empty:
            labels = [u.split(".")[0] for u in user_cases_global.index]
            colors_cases = ["mediumseagreen" if u == best_picker_qty_name else "mediumseagreen" for u in user_cases_global.index]
            bars = ax1.barh(labels, user_cases_global.values, color=colors_cases, height=0.72)
            style_horizontal_axis(ax1, user_cases_global.values)
            ax1.bar_label(bars, labels=[f"{v:,.0f}" for v in user_cases_global.values], padding=6, fontsize=9, fontweight="bold")
        ax1.set_title("SUMMARY CASES BY USER", fontweight="bold")

        owner_cases = (
            df_orders_final[df_orders_final["DATE"] == dia]
            .groupby("OWNER")["PICK QTY"]
            .sum()
            .sort_values(ascending=True)
        )
        
        if not owner_cases.empty:
            labels = [u.split(".")[0] for u in owner_cases.index]
            colors_orders = ["lightseagreen" if u == best_picker_orders_name else "lightseagreen" for u in owner_cases.index]
            bars = ax2.barh(labels, owner_cases.values, color=colors_orders, height=0.72)
            style_horizontal_axis(ax2, owner_cases.values)
            ax2.bar_label(bars, labels=[f"{v:,.0f}" for v in owner_cases.values], padding=6, fontsize=9, fontweight="bold")
        ax2.set_title("SUMMARY QTY BY OWNER", fontweight="bold")

        if not cases_hour_global.empty:
            ax3.plot(cases_hour_global.index, cases_hour_global.values, linewidth=4.0, color="teal")
        ax3.set_title("SUMMARY CASES BY HOUR", fontweight="bold")
        ax3.set_xticks(cases_hour_global.index)

        if not df_ordergroup_dist.empty:
            table_df = df_ordergroup_dist.copy()
            user_labels = [u.split(".")[0] for u in table_df.index]
            y = np.arange(len(user_labels))
            left = np.zeros(len(user_labels))
            palette = plt.cm.tab20(np.linspace(0, 1, max(1, len(table_df.columns))))
            for order_group, color in zip(table_df.columns, palette):
                values = table_df[order_group].values
                ax4.barh(y, values, left=left, label=str(order_group), color=color)
                labels_pct = [f"{v:.1f}%" if v >= 5 else "" for v in values]
                ax4.bar_label(
                    ax4.containers[-1],
                    labels=labels_pct,
                    label_type="center",
                    fontsize=7,
                    color="white",
                    fontweight="bold",
                )
                left = left + values
            ax4.set_yticks(y)
            ax4.set_yticklabels(user_labels, fontsize=8)
            ax4.set_xlim(0, 100)
            ax4.set_title("ORDER GROUP DISTRIBUTION", fontweight="bold")
            ax4.legend(title="ORDER GROUP", fontsize=7, ncol=2)
        else:
            ax4.set_axis_off()

        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)

    return output_path


if __name__ == "__main__":
    task = normalize_excel_input(input("Introduce el archivo del task: "))
    detail = normalize_excel_input(input("Introduce el archivo del pick detail: "))
    orders = normalize_excel_input(input("Introduce el archivo de las orders: "))
    asn = normalize_excel_input(input("Introduce el archivo de las ASN: "))
    transactions = normalize_excel_input(input("Introduce el archivo de transactions: "))
    pack = normalize_excel_input(input("Introduce el archivo pack (Enter para pack.xlsx): "), default="pack.xlsx")
    output_dir = input("Introduce la carpeta de salida (Enter para actual): ").strip() or "."

    output_path = process_productivity(task, detail, orders, asn, transactions, pack, output_dir)
    print(f"Archivo Excel generado: {output_path}")
