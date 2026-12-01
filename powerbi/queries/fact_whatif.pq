// fact_whatif - Power Query M (DataFolder = folder holding the processed CSVs)
let
    Source = Csv.Document(File.Contents(DataFolder & "fact_whatif.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    BlanksToNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    Typed = Table.TransformColumnTypes(BlanksToNull, {{"extra_sessions", Int64.Type}, {"month_start", type date}, {"month_label", type text}, {"month_order", Int64.Type}, {"treatment_function", type text}, {"is_projection", Int64.Type}, {"pathways", Int64.Type}, {"within_18", Int64.Type}, {"over_52", Int64.Type}, {"over_65", Int64.Type}}, "en-US")
in
    Typed
