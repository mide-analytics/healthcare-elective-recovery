// fact_diagnostics - Power Query M (DataFolder = folder holding the processed CSVs)
let
    Source = Csv.Document(File.Contents(DataFolder & "fact_diagnostics.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    BlanksToNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    Typed = Table.TransformColumnTypes(BlanksToNull, {{"month_start", type date}, {"site_id", type text}, {"test", type text}, {"waiting_list", Int64.Type}, {"waiting_6plus", Int64.Type}, {"waiting_13plus", Int64.Type}, {"tests_performed", Int64.Type}}, "en-US")
in
    Typed
