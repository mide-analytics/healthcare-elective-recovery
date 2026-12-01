// fact_theatre_session - Power Query M (DataFolder = folder holding the processed CSVs)
let
    Source = Csv.Document(File.Contents(DataFolder & "fact_theatre_session.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    BlanksToNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    Typed = Table.TransformColumnTypes(BlanksToNull, {{"session_id", type text}, {"session_date", type date}, {"site_id", type text}, {"theatre", type text}, {"session", type text}, {"treatment_function", type text}, {"planned_minutes", Int64.Type}, {"late_start_min", type number}, {"early_finish_min", type number}, {"touch_time_min", type number}, {"cases_booked", Int64.Type}, {"cases_done", Int64.Type}, {"touch_valid", Int64.Type}, {"capped_touch_min", type number}, {"cancellations", Int64.Type}}, "en-US")
in
    Typed
