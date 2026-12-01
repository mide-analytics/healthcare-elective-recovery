// fact_rtt_equity - Power Query M (DataFolder = folder holding the processed CSVs)
let
    Source = Csv.Document(File.Contents(DataFolder & "fact_rtt_equity.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    BlanksToNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    Typed = Table.TransformColumnTypes(BlanksToNull, {{"month_start", type date}, {"treatment_function", type text}, {"imd_quintile", type text}, {"age_band", type text}, {"pathways", Int64.Type}, {"within_18", Int64.Type}, {"over_52", Int64.Type}}, "en-US")
in
    Typed
