// dim_function - Power Query M (DataFolder = folder holding the processed CSVs)
let
    Source = Csv.Document(File.Contents(DataFolder & "dim_function.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    BlanksToNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    Typed = Table.TransformColumnTypes(BlanksToNull, {{"treatment_function", type text}, {"function_short", type text}, {"tfc_code", type text}, {"surgical", Int64.Type}, {"hub_eligible", Int64.Type}, {"function_order", Int64.Type}}, "en-US")
in
    Typed
