// dim_procedure - Power Query M (DataFolder = folder holding the processed CSVs)
let
    Source = Csv.Document(File.Contents(DataFolder & "dim_procedure.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    BlanksToNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    Typed = Table.TransformColumnTypes(BlanksToNull, {{"procedure", type text}, {"treatment_function", type text}, {"bads_basket", Int64.Type}, {"bads_day_case_ambition", type number}, {"tariff_gbp", Int64.Type}, {"procedure_short", type text}, {"procedure_order", Int64.Type}}, "en-US")
in
    Typed
