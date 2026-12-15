Attribute VB_Name = "ReportRefresh"
Option Explicit

' Run RefreshReport with the SupplyIQ report as the active workbook.
Public Sub RefreshReport()
    Application.CalculateFull          ' recalculates the COUNTIFS summary
    FormatSheets
    HighlightReorder
    BuildRankedSuppliers
    MsgBox "Report refreshed."
End Sub

' Consistent header style and column widths on every sheet
Private Sub FormatSheets()
    Dim ws As Worksheet
    For Each ws In ActiveWorkbook.Worksheets
        With ws.UsedRange.Rows(1)
            .Font.Bold = True
            .Font.Color = RGB(255, 255, 255)
            .Interior.Color = RGB(31, 78, 120)
        End With
        ws.UsedRange.Columns.AutoFit
    Next ws
End Sub

' Conditional format: red fill where status is "Reorder now"
Private Sub HighlightReorder()
    Dim ws As Worksheet, col As Variant, last As Long, rng As Range
    Set ws = ActiveWorkbook.Worksheets("Inventory")
    col = Application.Match("status", ws.Rows(1), 0)
    last = ws.Cells(ws.Rows.Count, 1).End(xlUp).Row
    If IsError(col) Or last < 2 Then Exit Sub
    Set rng = ws.Range(ws.Cells(2, col), ws.Cells(last, col))
    rng.FormatConditions.Delete        ' safe to run twice
    rng.FormatConditions.Add(Type:=xlCellValue, Operator:=xlEqual, _
        Formula1:="=""Reorder now""").Interior.Color = RGB(255, 199, 206)
End Sub

' Loop through suppliers, copy name and score, then sort and number them
Private Sub BuildRankedSuppliers()
    Dim src As Worksheet, out As Worksheet
    Dim nameCol As Variant, scoreCol As Variant, r As Long, last As Long
    Set src = ActiveWorkbook.Worksheets("Suppliers")
    nameCol = Application.Match("supplier", src.Rows(1), 0)
    scoreCol = Application.Match("score", src.Rows(1), 0)
    If IsError(nameCol) Or IsError(scoreCol) Then Exit Sub
    On Error Resume Next
    Set out = ActiveWorkbook.Worksheets("Ranked Suppliers")
    On Error GoTo 0
    If out Is Nothing Then
        Set out = ActiveWorkbook.Worksheets.Add(After:=src)
        out.Name = "Ranked Suppliers"
    End If
    out.Cells.Clear
    out.Range("A1:C1").Value = Array("Rank", "Supplier", "Score")
    last = src.Cells(src.Rows.Count, nameCol).End(xlUp).Row
    If last < 2 Then Exit Sub
    For r = 2 To last
        out.Cells(r, 2).NumberFormat = "@"   ' keep names as text
        out.Cells(r, 2).Value = src.Cells(r, nameCol).Value
        out.Cells(r, 3).Value = src.Cells(r, scoreCol).Value
    Next r
    out.Range("B1:C" & last).Sort Key1:=out.Range("C2"), Order1:=xlDescending, Header:=xlYes
    For r = 2 To last
        out.Cells(r, 1).Value = r - 1
    Next r
    out.Range("A1:C1").Font.Bold = True
    out.Columns("A:C").AutoFit
End Sub
